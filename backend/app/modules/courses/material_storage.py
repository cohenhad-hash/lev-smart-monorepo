"""Read-only private storage adapter. Never follow a URL supplied by a row."""
import os
from pathlib import PurePosixPath
from urllib.parse import quote, unquote, urlsplit


class StorageUnavailable(Exception):
    pass


class InvalidObject(Exception):
    pass


PREVIEW = {".pdf": "application/pdf", ".png": "image/png",
           ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".txt": "text/plain"}


def object_key(value, course_id, origin, bucket):
    parsed = urlsplit(value)
    prefix = f"{origin}/storage/v1/object/authenticated/{bucket}/"
    if parsed.scheme or parsed.netloc:
        if not value.startswith(prefix):
            raise InvalidObject
        value = value[len(prefix):]
    key = unquote(value)
    parts = key.split("/")
    if (len(parts) < 2 or parts[0] != str(course_id)
            or any(p in ("", ".", "..") for p in parts)
            or any(c in key for c in "\\%?#") or not key.isprintable()):
        raise InvalidObject
    return key


def private_file(value, course_id, token, *, transport=None):
    origin = os.getenv("SUPABASE_URL", "").rstrip("/")
    bucket = os.getenv("COURSE_MATERIALS_BUCKET", "")
    api_key = os.getenv("SUPABASE_ANON_KEY")
    if not (origin and bucket and api_key):
        raise StorageUnavailable
    key = object_key(value, course_id, origin, bucket)
    if transport is None:
        import httpx
        transport = httpx.get
    response = transport(
        f"{origin}/storage/v1/object/authenticated/{quote(bucket, safe='')}/{quote(key)}",
        headers={"Authorization": f"Bearer {token}", "apikey": api_key},
        follow_redirects=False, timeout=20,
    )
    if response.status_code in (400, 401, 403, 404):
        raise InvalidObject
    if response.status_code != 200:
        raise StorageUnavailable
    path = PurePosixPath(key)
    return path.name, PREVIEW.get(path.suffix.lower()), response.content
