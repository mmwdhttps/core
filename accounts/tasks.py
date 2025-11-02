from django.utils import timezone
from django.core.files.storage import storages
from decouple import config
from celery import shared_task
from datetime import timedelta
from kavenegar import KavenegarAPI, APIException, HTTPException
from accounts.models import user
from bucket import bucket


@shared_task(
    autoretry_for=(Exception,), retry_backoff=True, retry_jitter=True, max_retries=5
)
def send_otp_code(phone_number, code):
    try:

        api = KavenegarAPI(config("KavenegarAPI", "test"))
        params = {
            "receptor": phone_number,
            "template": "SchoolOTP",
            "token": code,
            "type": "sms",
        }
        api.verify_lookup(params)
    except APIException as e:
        print(f"error sending otp code: {e}")
    except HTTPException as e:
        print(e)


@shared_task
def delete_expired_otp_code():
    expired_time = timezone.now() - timedelta(minutes=2)
    deleted, _ = user.OtpCode.objects.filter(created_date__lt=expired_time).delete()
    return {"deleted": deleted}


# TODO: can be async?
def all_bucket_objects_task():
    result = bucket.get_objects()
    return result


@shared_task(
    name="accounts.tasks.delete_file_at_path",
    autoretry_for=(Exception,),
    retry_backoff=3,
    retry_jitter=True,
    max_retries=5,
)
def delete_file_at_path(name):
    if not name:
        return "no_path"
    storage = storages["default"]
    storage.delete(name)
    return "deleted"
