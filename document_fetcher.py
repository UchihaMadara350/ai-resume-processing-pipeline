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


def download_document(url):
    validate_url(url)

    response = requests.get(
        url,
        timeout=TIMEOUT,
        stream=True,
        allow_redirects=True,
        headers={
            "User-Agent": "ResumeParser/1.0",
            "Accept": "application/pdf",
        },
    )

    response.raise_for_status()

    chunks = []
    total_size = 0

    for chunk in response.iter_content(chunk_size=64 * 1024):
        if not chunk:
            continue

        total_size += len(chunk)

        if total_size > MAX_FILE_SIZE:
            raise ValueError("Document exceeds the maximum allowed size.")

        chunks.append(chunk)

    file_bytes = b"".join(chunks)

    if not file_bytes:
        raise ValueError("Downloaded document is empty.")

    if not file_bytes.startswith(b"%PDF-"):
        raise ValueError("Downloaded file is not a valid PDF.")

    sha256 = hashlib.sha256(file_bytes).hexdigest()

    return file_bytes, sha256
