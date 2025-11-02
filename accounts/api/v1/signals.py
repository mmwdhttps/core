from django.contrib.auth import get_user_model
from accounts.models import profile, UserType
from django.db.models import signals
from django.dispatch import receiver

User = get_user_model()


@receiver(signals.post_save, sender=User)
def save_profile(sender, instance, created, **kwargs):
    if created:
        user_type, _ = UserType.objects.get_or_create(type="student")
        profile.Profile.objects.create(user=instance, user_type=user_type)


@receiver(signals.post_save, sender=User)
def sync_profile_type_from_user(sender, instance, created, **kwargs):
    desired_type = "teacher" if instance.is_admin else "student"
    valid_phone_number = True if desired_type == "teacher" else False
    ut, _ = UserType.objects.get_or_create(type=desired_type)
    profile.Profile.objects.filter(user=instance).update(user_type=ut, valid_phone_number=valid_phone_number)


@receiver(signals.post_save, sender=profile.Profile)
def sync_user_admin_from_profile(sender, instance, **kwargs):
    is_teacher = getattr(instance.user_type, "type", None) == "teacher"
    if instance.user.is_admin != is_teacher:
        User.objects.filter(pk=instance.user_id).update(is_admin=is_teacher)
