import random
import string
import uuid
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.contrib.auth import get_user_model
from django.core.validators import validate_email
from .user import UserType

User = get_user_model()


def _generate_scratch_code():
    prefix = "sc"
    number = "".join(random.choices(string.digits, k=5))
    return f"{prefix}{number}"


def generate_unique_scratch_code():
    while True:
        code = _generate_scratch_code()
        if not Profile.objects.filter(scratch_code=code).exists():
            return code


def generate_unique_user_code():
    while True:
        code = "".join(random.choices(string.digits, k=6))
        if not Profile.objects.filter(user_code=code).exists():
            return code


class Profile(models.Model):
    CHOICES = (
        ("male", "Male"),
        ("female", "Female"),
        ("other", "Other"),
    )
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="uprofile")
    user_type = models.ForeignKey(
        UserType,
        on_delete=models.CASCADE,
        related_name="user_type",
        null=True,
        blank=True,
    )
    user_code = models.CharField(
        default=generate_unique_user_code,
        unique=True,
        max_length=6,
        db_index=True,
    )
    fullname = models.CharField(max_length=100, blank=True, null=True)
    scratch_code = models.CharField(
        max_length=7,
        default=generate_unique_scratch_code,
        unique=True,
        db_index=True,
    )
    email = models.EmailField(
        max_length=255, blank=True, null=True, validators=[validate_email]
    )
    birthday = models.DateField(blank=True, null=True)
    gender = models.CharField(
        max_length=10, choices=CHOICES, default="male", blank=True, null=True
    )
    valid_phone_number = models.BooleanField(default=False)
    bio = models.TextField(blank=True, null=True)
    image = models.ImageField(blank=True, null=True)
    created_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            # Enforce email uniqueness only when not null, case-insensitive.
            models.UniqueConstraint(
                Lower("email"),
                condition=Q(email__isnull=False),
                name="uniq_profile_email_ci_when_present",
            ),
            # Extra safety: ensure the scratch_code matches "sc\d{5}" at DB level
            models.CheckConstraint(
                check=models.Q(scratch_code__regex=r"^sc\d{5}$"),
                name="check_scratch_code_format_sc_5digits",
            ),
        ]
        indexes = [
            models.Index(Lower("email"), name="idx_profile_email_ci"),
        ]
        ordering = ["-created_date"]

    def __str__(self):
        return self.user.phone_number
