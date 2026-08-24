import hashlib
from urllib.parse import urlparse

import requests


MAX_FILE_SIZE = 10 * 1024 * 1024
TIMEOUT = 20


def validate_url(url):
    parsed = urlparse(url)

    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only HTTP and HTTPS URLs are allowed.")

    if not parsed.netloc:
        raise ValueError("Invalid document URL.")


def detect_file_type(file_bytes, content_type=""):
    content_type = content_type.lower()

    if file_bytes.startswith(b"%PDF-"):
        return "pdf"

    if file_bytes.startswith(b"PK\x03\x04"):
        if (
            "wordprocessingml" in content_type
            or "officedocument.word" in content_type
        ):
            return "docx"

        if (
            "spreadsheetml" in content_type
            or "officedocument.spreadsheet" in content_type
        ):
            return "xlsx"

        return "zip"

    if file_bytes.startswith(b"\xFF\xD8\xFF"):
        return "jpg"

    if file_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"

    if file_bytes.startswith(b"GIF87a") or file_bytes.startswith(b"GIF89a"):
        return "gif"

    return "unknown"


def download_document(url):
    validate_url(url)

    response = requests.get(
        url,
        timeout=TIMEOUT,
        stream=True,
        allow_redirects=True,
        headers={
            "User-Agent": "ResumeParser/1.0",
            "Accept": "*/*",
        },
    )

    response.raise_for_status()

    content_type = response.headers.get("Content-Type", "").lower()

    chunks = []
    total_size = 0

    for chunk in response.iter_content(chunk_size=64 * 1024):
        if not chunk:
            continue

        total_size += len(chunk)

        if total_size > MAX_FILE_SIZE:
            raise ValueError(
                "Document exceeds the maximum allowed size."
            )

        chunks.append(chunk)

    file_bytes = b"".join(chunks)

    if not file_bytes:
        raise ValueError("Downloaded document is empty.")

    file_type = detect_file_type(
        file_bytes,
        content_type,
    )

    sha256 = hashlib.sha256(file_bytes).hexdigest()

    return {
        "url": url,
        "content_type": content_type,
        "file_type": file_type,
        "size": len(file_bytes),
        "sha256": sha256,
        "bytes": file_bytes,
    }
