import random
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import transaction
from django.db.transaction import atomic
from django.utils import timezone
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework_simplejwt.token_blacklist.models import (
    OutstandingToken,
    BlacklistedToken,
)
from rest_framework import viewsets, mixins
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter
from . import serializers
from accounts.tasks import send_otp_code
from accounts.models import user, profile
from permissions import IsOwnerOnly
from pagination import DefaultPagination
from datetime import timedelta

User = get_user_model()


def tokens_for_user(user):
    refresh = RefreshToken.for_user(user)
    return {
        "refresh": str(refresh),
        "access": str(refresh.access_token),
    }


class SignUpAPIView(GenericAPIView):
    """Get User info and send otp code"""

    serializer_class = serializers.SignUpSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            random_code = random.randint(1000, 9999)

            if User.objects.filter(
                phone_number=serializer.validated_data["phone_number"], is_verified=True
            ).exists():
                return Response(
                    {"detail": "User already registered."},
                    status=status.HTTP_409_CONFLICT,
                )
            # rate_key = f"otp_rate:{serializer.validated_data['phone_number']}"
            # if cache.get(rate_key):
            #     return Response(
            #         {"detail": "OTP already sent. Try again after 2 minutes."},
            #         status=status.HTTP_429_TOO_MANY_REQUESTS,
            #     )
            # cache.set(rate_key, True, 120)
            user.OtpCode.objects.filter(
                phone_number=serializer.validated_data["phone_number"]
            ).delete()
            user.OtpCode.objects.create(
                phone_number=serializer.validated_data["phone_number"], code=random_code
            )
            registration_info = {
                "phone_number": serializer.validated_data["phone_number"],
                "password": serializer.validated_data["password"],
            }
            if cache.get("registration_info") is None:
                cache.set("registration_info", registration_info, timeout=120)

            send_otp_code.delay(serializer.validated_data["phone_number"], random_code)

            return Response(
                f"we sent a registration code to {serializer.validated_data['phone_number']}",
                status=status.HTTP_200_OK,
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class VerifyAPIView(GenericAPIView):
    """Create user and profile"""

    serializer_class = serializers.VerifySerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user_registration_info = cache.get("registration_info")
        if not user_registration_info:
            return Response(
                {"error": "we don't have registration info"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            with transaction.atomic():
                code_instance = (
                    user.OtpCode.objects.filter(
                        phone_number=user_registration_info["phone_number"]
                    )
                    .order_by("-id")
                    .first()
                )
                if not code_instance:
                    return Response(
                        {"detail": "Verification code expired or not found."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                expired_time = timezone.now() - timedelta(minutes=2)
                expired_otp = user.OtpCode.objects.filter(
                    created_date__lt=expired_time,
                    phone_number=user_registration_info["phone_number"],
                )
                if expired_otp.exists():
                    expired_otp.delete()
                    return Response(
                        {"detail": "Your code expired."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if User.objects.filter(
                    phone_number=user_registration_info["phone_number"],
                    is_verified=True,
                ).exists():
                    code_instance.delete()
                    cache.delete("registration_info")
                    return Response(
                        {"detail": "User already exists."},
                        status=status.HTTP_409_CONFLICT,
                    )
                if serializer.validated_data["code"] != code_instance.code:
                    return Response(
                        {"detail": "Incorrect code."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                user_obj, created = User.objects.get_or_create(
                    phone_number=user_registration_info["phone_number"],
                    defaults={"is_verified": True},
                )
                if created:
                    user_obj.set_password(user_registration_info["password"])
                else:
                    if not user_obj.is_verified:
                        user_obj.is_verified = True
                user_obj.save()

                code_instance.delete()
            cache.delete("registration_info")
            if profile.Profile.objects.filter(user=user_obj).exists():
                profile_uuid = profile.Profile.objects.get(user=user_obj).uuid
            tokens = tokens_for_user(user_obj)
            payload = {
                "detail": "User registered and logged in.",
                "user_id": user_obj.pk,
                "phone_number": user_obj.phone_number,
                "profile_uuid": profile_uuid,
                **tokens,
            }
            return Response(payload, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class CustomTokenObtainPairView(TokenObtainPairView):
    """Login and return (access, refresh) tokens"""

    serializer_class = serializers.CustomTokenObtainPairSerializer


class LogoutAllAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        tokens = OutstandingToken.objects.filter(user=request.user)
        for t in tokens:
            BlacklistedToken.objects.get_or_create(token=t)
        user = request.user
        user.access_revoked_at = timezone.now()
        user.save(update_fields=["access_revoked_at"])

        return Response(
            {"detail": "All sessions logged out."}, status=status.HTTP_205_RESET_CONTENT
        )


class ChangePasswordView(GenericAPIView):
    serializer_class = serializers.ChangePasswordSerializer
    model = User
    permission_classes = [IsOwnerOnly]

    def get_object(self):
        return self.request.user

    def put(self, request, *args, **kwargs):
        self.object = self.get_object()
        serializer = self.get_serializer(data=request.data)
        try:
            if serializer.is_valid():
                if not self.object.check_password(
                    serializer.validated_data["old_password"]
                ):
                    return Response(
                        {"Old Password": ["Wrong password."]},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                if self.object.check_password(
                    serializer.validated_data["new_password"]
                ) == self.object.check_password(
                    serializer.validated_data["old_password"]
                ):
                    return Response(
                        {"detail": "Password can't be the same as the old password."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                with transaction.atomic():
                    self.object.set_password(serializer.validated_data["new_password"])
                    self.object.save()
                    for t in OutstandingToken.objects.filter(user=self.object):
                        BlacklistedToken.objects.get_or_create(token=t)

                    self.object.access_revoked_at = timezone.now()
                    self.object.save(update_fields=["access_revoked_at"])
                    return Response(
                        {"detail": "Password changed successfully"},
                        status=status.HTTP_200_OK,
                    )
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class ForgetPasswordView(GenericAPIView):
    serializer_class = serializers.ForgetPasswordSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            if not User.objects.filter(
                phone_number=serializer.validated_data["phone_number"], is_verified=True
            ).exists():
                return Response(
                    {"detail": "You must signup first"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            key = f"otp_rate:{serializer.validated_data['phone_number']}"
            if cache.get(key):
                return Response(
                    {"detail": "OTP already sent. Try again after 2 minutes."},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            cache.set(key, True, 120)
            random_code = random.randint(1000, 9999)
            user.OtpCode.objects.filter(
                phone_number=serializer.validated_data["phone_number"]
            ).delete()

            reset_password_info = {
                "phone_number": serializer.validated_data["phone_number"],
            }
            if cache.get("reset_password_info") is None:
                cache.set("reset_password_info", reset_password_info, timeout=60 * 3)

            user.OtpCode.objects.create(
                phone_number=serializer.validated_data["phone_number"], code=random_code
            )
            send_otp_code.delay(serializer.validated_data["phone_number"], random_code)
            return Response({"details": "we sent a code..."}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ForgetPasswordConfirmView(GenericAPIView):
    serializer_class = serializers.ForgetPasswordConfirmSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        reset_password_info = cache.get("reset_password_info")
        if serializer.is_valid():
            if not reset_password_info:
                return Response(
                    {"detail": "We don't have reset password info"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            code_instance = (
                user.OtpCode.objects.filter(
                    phone_number=reset_password_info["phone_number"]
                )
                .order_by("-id")
                .first()
            )
            if not code_instance:
                return Response(
                    {"detail": "Code expired or not found."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if serializer.validated_data["code"] == code_instance.code:
                try:
                    user_obj = User.objects.get(
                        phone_number=reset_password_info["phone_number"],
                        is_verified=True,
                    )
                except User.DoesNotExist:
                    return Response({"detail": "User not found."}, status=404)
                if user_obj.check_password(serializer.validated_data["new_password"]):
                    return Response(
                        {"detail": "Password can't be same"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                user_obj.set_password(serializer.validated_data["new_password"])
                user_obj.save()
                code_instance.delete()
                cache.delete("reset_password_info")
                for t in OutstandingToken.objects.filter(user=user_obj):
                    BlacklistedToken.objects.get_or_create(token=t)

                user_obj.access_revoked_at = timezone.now()
                user_obj.save(update_fields=["access_revoked_at"])
                return Response(
                    {"detail": "Password reset successfully"}, status=status.HTTP_200_OK
                )
            return Response(
                {"detail": "Wrong code"}, status=status.HTTP_400_BAD_REQUEST
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProfileViewSet(
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = serializers.ProfileSerializer
    permission_classes = [IsOwnerOnly]
    lookup_field = "uuid"
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["fullname", "user__phone_number"]
    ordering_fields = ["updated_date", "fullname"]
    pagination_class = DefaultPagination

    def get_queryset(self):
        if self.request.user.is_staff:
            return profile.Profile.objects.filter(user__is_superuser=False)
        elif self.request.user.is_admin:
            return profile.Profile.objects.filter(
                user__is_superuser=False,
                user__is_staff=False,
                user__is_admin=False,
                user_type__type="student",
            )
        return profile.Profile.objects.filter(user=self.request.user)

    @action(
        detail=False,
        methods=["get"],
        permission_classes=[IsAdminUser],
        url_path="teacher-list",
    )
    def teacher_list(self, request):
        """
        List admin profiles (example: is_admin True but not superusers).
        Returns a paginated, serialized response.
        """
        profile_obj = profile.Profile.objects.filter(
            user__is_admin=True, user__is_superuser=False, user_type__type="teacher"
        )
        profile_obj = self.filter_queryset(profile_obj)

        page = self.paginate_queryset(profile_obj)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(profile_obj, many=True)
        return Response(serializer.data)

    @action(
        detail=False,
        methods=["post"],
        permission_classes=[IsAdminUser],
        url_path="teacher-set",
    )
    def teacher_set(self, request):
        """
        Accepts either a single object or a list of objects:
        {
          "phone_number": "09xxxxxxxxx",
          "set_valid": true   # true -> teacher, false -> student
        }
        """
        serializer = serializers.SetAdminSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        phone_number = serializer.validated_data["phone_number"]
        make_teacher = serializer.validated_data["set_valid"]
        target_role = "teacher" if make_teacher else "student"

        user_type_obj, _ = user.UserType.objects.get_or_create(type=target_role)
        with transaction.atomic():
            profile_obj = profile.Profile.objects.filter(
                user__is_superuser=False, user__phone_number=phone_number
            ).first()
            if not profile_obj:
                return Response(
                    {"detail": "Profile not found"}, status=status.HTTP_404_NOT_FOUND
                )
            profile_obj.valid_phone_number = make_teacher
            profile_obj.user_type = user_type_obj
            profile_obj.save(update_fields=["user_type", "valid_phone_number"])
            profile_obj.user.is_admin = make_teacher
            profile_obj.user.save(update_fields=["is_admin"])

        return Response(
            {
                "phone number": phone_number,
                "role": target_role,
            },
            status=status.HTTP_200_OK,
        )
