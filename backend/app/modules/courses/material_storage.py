"""Read-only private storage adapter. Never follow a URL supplied by a row."""
import os
from pathlib import PurePosixPath
from urllib.parse import quote, parse_qs, urlsplit
from uuid import UUID


class StorageUnavailable(Exception):
    pass


class InvalidObject(Exception):
    pass


PREVIEW = {".pdf": "application/pdf", ".png": "image/png",
           ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".txt": "text/plain"}


def private_file(row, course_id, token, *, transport=None):
    origin = os.getenv("SUPABASE_URL", "").rstrip("/")
    bucket = os.getenv("COURSE_MATERIALS_BUCKET") or "course-materials"
    api_key = os.getenv("SUPABASE_ANON_KEY")
    if not origin or not api_key:
        raise StorageUnavailable
    key = row["storage_path"]
    name = row["original_filename"]
    folder = str(row["folder_id"] or "root")
    parts = key.split("/")
    if (len(parts) != 3 or parts[:2] != [str(course_id), folder]
            or len(parts[2]) < 38 or parts[2][36] != "-"
            or not key.isprintable() or not name.isprintable() or name in ("", ".", "..")
            or any(c in key for c in ("%", "?", "#", chr(92)))
            or "/" in name or chr(92) in name):
        raise InvalidObject
    try:
        UUID(parts[2][:36])
    except ValueError as exc:
        raise InvalidObject from exc
    if transport is None:
        import httpx
        transport = httpx.request
    url = f"{origin}/storage/v1/object/sign/{quote(bucket, safe='')}/{quote(key)}"
    signed = transport("POST", url, headers={"Authorization": f"Bearer {token}", "apikey": api_key},
                       json={"expiresIn": 60}, follow_redirects=False, timeout=10)
    check_status(signed)
    try:
        # Extract only the token. Never follow an external URL or return it to the browser.
        query = urlsplit(signed.json()["signedURL"]).query
        signature = parse_qs(query)["token"][0]
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        raise StorageUnavailable from exc
    response = transport("GET", url, params={"token": signature}, headers={"apikey": api_key},
                         follow_redirects=False, timeout=20)
    check_status(response)
    mime = PREVIEW.get(PurePosixPath(name).suffix.lower())
    return name, mime if mime == row["mime_type"] else None, response.content


def check_status(response):
    if response.status_code in (400, 401, 403, 404):
        raise InvalidObject
    if response.status_code != 200:
        raise StorageUnavailable
