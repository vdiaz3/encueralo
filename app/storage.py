"""Cliente S3 para DigitalOcean Spaces: subida, URLs firmadas y borrado."""
import boto3
from botocore.config import Config

from app import config

_client = None


def client():
    global _client
    if _client is None:
        _client = boto3.client(
            "s3",
            region_name=config.SPACES_REGION,
            endpoint_url=config.SPACES_ENDPOINT,
            aws_access_key_id=config.SPACES_KEY,
            aws_secret_access_key=config.SPACES_SECRET,
            config=Config(signature_version="s3v4"),
        )
    return _client


def upload_bytes(key: str, data: bytes, content_type: str) -> None:
    client().put_object(
        Bucket=config.SPACES_BUCKET,
        Key=key,
        Body=data,
        ContentType=content_type,
        ACL="private",
    )


def presigned_get(key: str, expires_minutes: int) -> str:
    return client().generate_presigned_url(
        "get_object",
        Params={"Bucket": config.SPACES_BUCKET, "Key": key},
        ExpiresIn=expires_minutes * 60,
    )


def presigned_put(key: str, expires_minutes: int) -> str:
    """URL firmada para que un tercero (el contenedor RunPod) suba un objeto."""
    return client().generate_presigned_url(
        "put_object",
        Params={"Bucket": config.SPACES_BUCKET, "Key": key, "ContentType": "video/mp4"},
        ExpiresIn=expires_minutes * 60,
    )


def delete(key: str) -> None:
    try:
        client().delete_object(Bucket=config.SPACES_BUCKET, Key=key)
    except Exception:
        pass  # borrado best-effort; el TTL/limpieza lo reintenta


def delete_prefix(prefix: str) -> None:
    resp = client().list_objects_v2(Bucket=config.SPACES_BUCKET, Prefix=prefix)
    for obj in resp.get("Contents", []):
        delete(obj["Key"])
