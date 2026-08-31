import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import requests


MAX_FILE_SIZE = 10 * 1024 * 1024
TIMEOUT = 20
MAX_REDIRECTS = 3


def _resolve_public_host(hostname):
    try:
        addresses = socket.getaddrinfo(
            hostname,
            None,
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror as error:
        raise ValueError(
            "Document URL hostname could not be resolved."
        ) from error

    if not addresses:
        raise ValueError(
            "Document URL hostname could not be resolved."
        )

    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])

        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            raise ValueError(
                "Document URL resolves to a restricted IP address."
            )


def validate_url(url):
    parsed = urlparse(url)

    if parsed.scheme not in {"http", "https"}:
        raise ValueError(
            "Only HTTP and HTTPS URLs are allowed."
        )

    if not parsed.hostname:
        raise ValueError(
            "Invalid document URL."
        )

    if parsed.username or parsed.password:
        raise ValueError(
            "Document URL must not contain credentials."
        )

    hostname = parsed.hostname.rstrip(".").lower()

    if hostname in {
        "localhost",
        "localhost.localdomain",
    } or hostname.endswith(".localhost"):
        raise ValueError(
            "Document URL hostname is not allowed."
        )

    _resolve_public_host(hostname)

    return parsed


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

    if (
        file_bytes.startswith(b"GIF87a")
        or file_bytes.startswith(b"GIF89a")
    ):
        return "gif"

    return "unknown"


def download_document(url):
    current_url = url

    for redirect_number in range(MAX_REDIRECTS + 1):
        validate_url(current_url)

        response = requests.get(
            current_url,
            timeout=TIMEOUT,
            stream=True,
            allow_redirects=False,
            headers={
                "User-Agent": "ResumeParser/1.0",
                "Accept": "*/*",
            },
        )

        if response.is_redirect or response.is_permanent_redirect:
            if redirect_number >= MAX_REDIRECTS:
                raise ValueError(
                    "Document URL exceeded the maximum redirect limit."
                )

            location = response.headers.get("Location")

            if not location:
                raise ValueError(
                    "Document redirect did not provide a destination."
                )

            current_url = urljoin(
                current_url,
                location,
            )
            response.close()
            continue

        response.raise_for_status()
        break

    else:
        raise ValueError(
            "Unable to resolve document URL."
        )

    content_type = response.headers.get(
        "Content-Type",
        "",
    ).lower()

    chunks = []
    total_size = 0

    try:
        for chunk in response.iter_content(
            chunk_size=64 * 1024
        ):
            if not chunk:
                continue

            total_size += len(chunk)

            if total_size > MAX_FILE_SIZE:
                raise ValueError(
                    "Document exceeds the maximum allowed size."
                )

            chunks.append(chunk)
    finally:
        response.close()

    file_bytes = b"".join(chunks)

    if not file_bytes:
        raise ValueError(
            "Downloaded document is empty."
        )

    file_type = detect_file_type(
        file_bytes,
        content_type,
    )

    return {
        "url": current_url,
        "content_type": content_type,
        "file_type": file_type,
        "size": len(file_bytes),
        "bytes": file_bytes,
    }
