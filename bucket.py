import boto3
from django.conf import settings
from botocore.config import Config


class Bucket:
    """CDN Bucket manager

    init method creates connection.

    NOTE:
        none of these methods are async.
        use public interface in tasks.py modules instead.

    """

    def __init__(self):
        self.conn = boto3.client(
            service_name="s3",
            aws_access_key_id=settings.STORAGES["default"]["OPTIONS"]["access_key"],
            aws_secret_access_key=settings.STORAGES["default"]["OPTIONS"]["secret_key"],
            endpoint_url=settings.STORAGES["default"]["OPTIONS"]["endpoint_url"],
            config=Config(
                s3={"addressing_style": "virtual"},
                signature_version="s3v4",
                region_name=settings.STORAGES["default"]["OPTIONS"]["region_name"],
            ),
        )
        self.bucket = settings.STORAGES["default"]["OPTIONS"]["bucket_name"]

    def get_objects(self):
        result = self.conn.list_objects_v2(Bucket=settings.STORAGES["default"]["OPTIONS"]["bucket_name"])
        if result["KeyCount"]:
            return result["Contents"]
        return None


bucket = Bucket()
