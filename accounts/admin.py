from django.contrib import admin
from django.contrib.admin import ModelAdmin
from django.contrib.auth.admin import UserAdmin
from accounts.models import user, profile

# Register your models here.


class CustomUserAdmin(UserAdmin):
    model = user.User
    list_display = [
        "phone_number",
        "is_admin",
        "is_staff",
        "is_active",
        "is_verified",
    ]
    list_filter = ["phone_number", "is_admin", "is_staff", "is_active"]
    search_fields = ["phone_number"]
    ordering = ["phone_number"]
    # for show fields
    fieldsets = (
        (
            "Authentication",
            {
                "fields": ("phone_number", "password"),
            },
        ),
        (
            "Permissions",
            {
                "fields": (
                    "is_staff",
                    "is_admin",
                    "is_active",
                    "is_superuser",
                    "is_verified",
                ),
            },
        ),
        (
            "Group Permissions",
            {
                "fields": ("groups", "user_permissions"),
            },
        ),
        (
            "Important Date",
            {
                "fields": ("last_login",),
            },
        ),
    )
    # for add new user from admin panel
    add_fieldsets = (
        (
            "Authentication",
            {
                "classes": ("wide",),
                "fields": (
                    "phone_number",
                    "password1",
                    "password2",
                    "is_active",
                    "is_admin",
                    "is_staff",
                    "is_superuser",
                    "is_verified",
                ),
            },
        ),
        (
            "group permissions",
            {
                "classes": ("wide",),
                "fields": ("groups", "user_permissions"),
            },
        ),
        (
            "important date",
            {
                "classes": ("wide",),
                "fields": ("last_login",),
            },
        ),
    )


admin.site.register(user.User, CustomUserAdmin)


@admin.register(user.UserType)
class UserTypeAdmin(admin.ModelAdmin):
    list_display = ["id", "type"]
    list_filter = ["type"]


@admin.register(profile.Profile)
class ProfileAdmin(admin.ModelAdmin):
    """Admin View for Profile"""

    list_display = (
        "id",
        "user",
        "uuid",
        "fullname",
        "valid_phone_number",
        "user_type",
        "user_code",
        "scratch_code",
        "email",
        "gender",
        "updated_date",
    )
    list_filter = (
        "user",
        "uuid",
        "valid_phone_number",
        "fullname",
        "user_code",
        "scratch_code",
        "updated_date",
    )
    raw_id_fields = ("user",)
    readonly_fields = (
        "created_date",
        "scratch_code",
        "user_code",
        "uuid",
    )
    search_fields = (
        "user",
        "fullname",
        "user_code",
        "scratch_code",
    )
    date_hierarchy = "updated_date"
    ordering = ("updated_date",)


@admin.register(user.OtpCode)
class OtpCodeAdmin(admin.ModelAdmin):
    list_display = ["id", "phone_number", "code"]
    list_filter = ["phone_number", "code"]
