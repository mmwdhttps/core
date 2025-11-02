from datetime import datetime, timezone
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.exceptions import AuthenticationFailed


class TimeGatedJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        revoked_at = getattr(user, "access_revoked_at", None)
        if revoked_at:
            iat = validated_token.get("iat")
            if iat:
                iat_dt = datetime.fromtimestamp(iat, tz=timezone.utc)
                if iat_dt <= revoked_at:
                    raise AuthenticationFailed("Access token has been revoked.")
        return user
