"""
s3_service.py
Handles AWS S3 file uploads for bill receipts.
Falls back gracefully if AWS credentials are not configured.
"""
import uuid
import boto3
from botocore.exceptions import ClientError, NoCredentialsError
from werkzeug.utils import secure_filename


def upload_to_s3(file_obj, config):
    """
    Upload a file-like object to AWS S3.
    Returns the public URL of the uploaded file.
    Raises Exception if upload fails (caller should fall back to local).
    """
    access_key = config.get("AWS_ACCESS_KEY_ID")
    secret_key = config.get("AWS_SECRET_ACCESS_KEY")
    region = config.get("AWS_REGION", "ap-south-1")
    bucket = config.get("AWS_S3_BUCKET", "rentsplit-bill-receipts")

    if not access_key or not secret_key:
        raise ValueError("AWS credentials not configured")

    filename = secure_filename(file_obj.filename)
    unique_key = f"bills/{uuid.uuid4().hex}_{filename}"

    s3_client = boto3.client(
        "s3",
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=region,
    )

    s3_client.upload_fileobj(
        file_obj,
        bucket,
        unique_key,
        ExtraArgs={"ContentType": file_obj.content_type or "application/octet-stream"},
    )

    url = f"https://{bucket}.s3.{region}.amazonaws.com/{unique_key}"
    return url
