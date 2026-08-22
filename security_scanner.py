from pathlib import Path


MAX_PDF_SIZE = 10 * 1024 * 1024


def scan_document(file_bytes):
    if not file_bytes:
        return {
            "safe": False,
            "reason": "Document is empty.",
        }

    if len(file_bytes) > MAX_PDF_SIZE:
        return {
            "safe": False,
            "reason": "Document exceeds maximum allowed size.",
        }

    if not file_bytes.startswith(b"%PDF-"):
        return {
            "safe": False,
            "reason": "File does not have a valid PDF signature.",
        }

    # Basic PDF content checks.
    text = file_bytes[:2_000_000].decode(
        "latin-1",
        errors="ignore",
    )

    suspicious_markers = [
        "/JavaScript",
        "/JS",
        "/Launch",
        "/EmbeddedFile",
        "/RichMedia",
    ]

    found = [
        marker
        for marker in suspicious_markers
        if marker in text
    ]

    if found:
        return {
            "safe": False,
            "reason": "Suspicious PDF features detected.",
            "markers": found,
        }

    return {
        "safe": True,
        "reason": "Basic security checks passed.",
        "markers": [],
    }
