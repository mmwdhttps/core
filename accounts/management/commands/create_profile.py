from django.core.management.base import BaseCommand
from faker import Faker
import random
import datetime
from accounts.models import user, profile


class Command(BaseCommand):
    help = "Create a new user with profile"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fake = Faker()

    def handle(self, *args, **options):
        phone = "09" + "".join(random.choices("0123456789", k=9))
        user_obj = user.User.objects.create_user(
            phone_number=phone,
            password="test@123456",
            is_verified=True,
        )
        profile_obj, _created = profile.Profile.objects.get_or_create(user=user_obj)
        profile_obj.fullname = self.fake.name()
        profile_obj.email = self.fake.email()
        profile_obj.user_type = random.choices(list(user.UserType.objects.all()))[0]
        profile_obj.birthday = datetime.date.today() - datetime.timedelta(days=18 * 365)
        profile_obj.bio = self.fake.paragraph(nb_sentences=4)
        profile_obj.gender = random.choice(["male", "female", "other"])
        profile_obj.save()
        self.stdout.write(self.style.SUCCESS(f"Created user {user_obj.phone_number}"))
