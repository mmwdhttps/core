from django.urls import path
from accounts.api.v1 import views
from accounts.api.v1.views import LogoutAllAPIView
from rest_framework.routers import SimpleRouter
from rest_framework_simplejwt.views import TokenRefreshView

app_name = "api_v1"

urlpatterns = [
    path("signup/", views.SignUpAPIView.as_view(), name="signup"),
    path("verify/", views.VerifyAPIView.as_view(), name="verify"),
    path("login/", views.CustomTokenObtainPairView.as_view(), name="login"),
    path("jwt/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("logout/", LogoutAllAPIView.as_view(), name="logout"),
    path(
        "change-password/", views.ChangePasswordView.as_view(), name="change_password"
    ),
    path(
        "forget-password/", views.ForgetPasswordView.as_view(), name="forget_password"
    ),
    path(
        "forget-password-confirm/",
        views.ForgetPasswordConfirmView.as_view(),
        name="forget_password_confirm",
    ),
]

router = SimpleRouter()
router.register("profile", views.ProfileViewSet, basename="profile")
urlpatterns += router.urls
