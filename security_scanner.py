MAX_FILE_SIZE = 10 * 1024 * 1024


def _pdf_scan(file_bytes):
    if not file_bytes.startswith(b"%PDF-"):
        return {
            "safe": False,
            "reason": "Invalid PDF signature.",
        }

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
        "reason": "Basic PDF security checks passed.",
        "markers": [],
    }


def _office_scan(file_bytes, file_type):
    # DOCX/XLSX are ZIP-based Office Open XML containers.
    if not file_bytes.startswith(b"PK\x03\x04"):
        return {
            "safe": False,
            "reason": f"Invalid {file_type.upper()} container signature.",
        }

    # Basic archive-level checks. This is not a malware scanner.
    text = file_bytes[:2_000_000].decode(
        "latin-1",
        errors="ignore",
    )

    suspicious_markers = [
        "vbaProject.bin",
        "msi",
        "powershell",
        "cmd.exe",
        "wscript",
        "cscript",
    ]

    found = [
        marker
        for marker in suspicious_markers
        if marker.lower() in text.lower()
    ]

    if found:
        return {
            "safe": False,
            "reason": f"Suspicious {file_type.upper()} content detected.",
            "markers": found,
        }

    return {
        "safe": True,
        "reason": f"Basic {file_type.upper()} security checks passed.",
        "markers": [],
    }


def scan_document(file_bytes, file_type="pdf"):
    if not file_bytes:
        return {
            "safe": False,
            "reason": "Document is empty.",
        }

    if len(file_bytes) > MAX_FILE_SIZE:
        return {
            "safe": False,
            "reason": "Document exceeds maximum allowed size.",
        }

    if file_type == "pdf":
        return _pdf_scan(file_bytes)

    if file_type in {"docx", "xlsx"}:
        return _office_scan(file_bytes, file_type)

    return {
        "safe": False,
        "reason": f"Unsupported document type: {file_type}",
    }
