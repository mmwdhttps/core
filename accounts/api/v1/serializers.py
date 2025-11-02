import re
from django.db import transaction
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core import exceptions
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from accounts.models import profile
from accounts.models.user import UserType
from accounts.tasks import delete_file_at_path


def validate_phone_number(value: str):
    if not isinstance(value, str):
        raise serializers.ValidationError("Phone number must be a string.")
    value = value.strip()

    if not re.fullmatch(r"09\d{9}", value):
        raise serializers.ValidationError(
            "Invalid phone number format. Expected 11 digits starting with '09'."
        )
    return value


class SignUpSerializer(serializers.ModelSerializer):
    phone_number = serializers.CharField(validators=[validate_phone_number])
    password2 = serializers.CharField(
        style={"input_type": "password"}, write_only=True, label="confirm_password"
    )
    password = serializers.CharField(
        style={"input_type": "password"}, write_only=True, label="password"
    )

    class Meta:
        model = get_user_model()
        fields = ("phone_number", "password", "password2")

    def validate(self, data):
        if data["password"] != data["password2"]:
            raise serializers.ValidationError("Passwords don't match")
        try:
            validate_password(data["password"])
        except ValidationError as e:
            raise serializers.ValidationError({"password": e.messages})
        return data


class VerifySerializer(serializers.Serializer):
    code = serializers.IntegerField()

    def validate(self, data):
        if data["code"] <= 0:
            raise serializers.ValidationError("Invalid code")
        return data


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    phone_number = serializers.CharField(validators=[validate_phone_number])

    def validate(self, attrs):
        validated_data = super().validate(attrs)
        validated_data["user_id"] = self.user.id
        validated_data["phone_number"] = self.user.phone_number
        if profile.Profile.objects.filter(user=self.user).exists():
            validated_data["profile_uuid"] = profile.Profile.objects.get(
                user=self.user
            ).uuid
        if not self.user.is_verified:
            raise serializers.ValidationError(
                {"detail": "This account has not been verified"}
            )
        return validated_data


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True, label="Old password")
    new_password = serializers.CharField(required=True, label="New password")
    new_password2 = serializers.CharField(required=True, label="Confirm new password")

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password2"]:
            raise serializers.ValidationError("Passwords don't match")
        try:
            validate_password(attrs["new_password"])
        except exceptions.ValidationError as e:
            raise serializers.ValidationError({"New Password": list(e.messages)})
        return super().validate(attrs)


class ForgetPasswordSerializer(serializers.Serializer):
    phone_number = serializers.CharField(
        required=True, label="Phone number", validators=[validate_phone_number]
    )


class ForgetPasswordConfirmSerializer(serializers.Serializer):
    code = serializers.IntegerField()
    new_password = serializers.CharField(required=True, label="New password")
    new_password2 = serializers.CharField(required=True, label="Confirm new password")

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password2"]:
            raise serializers.ValidationError("Passwords don't match")
        try:
            validate_password(attrs["new_password"])
        except exceptions.ValidationError as e:
            raise serializers.ValidationError({"New Password": list(e.messages)})
        return attrs


class ProfileSerializer(serializers.ModelSerializer):
    user = serializers.StringRelatedField(read_only=True)
    user_type = serializers.SlugRelatedField(
        slug_field="type",
        queryset=UserType.objects.all(),
        required=False,
        allow_null=True,
    )
    # user_code = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = profile.Profile
        exclude = (
            "created_date",
            "updated_date",
        )
        read_only_fields = (
            "scratch_code",
            "id",
            "user",
            "uuid",
        )

    def validate(self, data):
        for field in ["user", "scratch_code", "id"]:
            if field in self.initial_data:
                raise ValidationError(f"You can't fill the {field} field manually")

        # user_type = data.get("user_type")
        # if user_type and user_type.type == "teacher":
        #     provided_code = data.get("user_code")
        #     if not provided_code:
        #         raise ValidationError(
        #             {"user_code": "This field is required to become a teacher."}
        #         )
        #     request = self.context.get("request")
        #     if not request and not request.user.is_verified:
        #         raise ValidationError("Request user not found in serializer context.")
        #     if provided_code != request.user.uprofile.user_code:
        #         raise ValidationError(
        #             {"user_code": "Wrong code: You're not a teacher."}
        #         )

        return data

    def create(self, validated_data):
        if "user" not in validated_data and self.context.get("request"):
            validated_data["user"] = self.context["request"].user
        return super().create(validated_data)

    def update(self, instance, validated_data):
        old_name = instance.image.name if instance.image else None
        instance = super().update(instance, validated_data)
        new_name = instance.image.name if instance.image else None

        if old_name and old_name != new_name:
            transaction.on_commit(lambda: delete_file_at_path.delay(old_name))

        return instance


class SetAdminSerializer(serializers.Serializer):
    phone_number = serializers.CharField(
        required=True, label="Phone number", validators=[validate_phone_number]
    )
    set_valid = serializers.BooleanField(default=False, label="Set as teacher")

    def validate(self, attrs):
        if "set_valid" not in attrs:
            raise serializers.ValidationError("'set_valid' field is mandatory")
        return attrs
