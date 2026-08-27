import subprocess
import tempfile
from pathlib import Path


MAX_FILE_SIZE = 10 * 1024 * 1024
CLAMSCAN_TIMEOUT = 30


def _clamav_scan(file_bytes, file_type):
    suffix = f".{file_type}"
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            suffix=suffix,
            delete=False,
        ) as temp_file:
            temp_path = Path(temp_file.name)
            temp_file.write(file_bytes)

        temp_path.chmod(0o644)

        result = subprocess.run(
            [
                "clamdscan",
                "--no-summary",
                str(temp_path),
            ],
            capture_output=True,
            text=True,
            timeout=CLAMSCAN_TIMEOUT,
        )

        if result.returncode == 0:
            return {
                "safe": True,
                "status": "safe",
                "reason": "ClamAV scan passed.",
                "scanner": "clamdscan",
            }

        if result.returncode == 1:
            return {
                "safe": False,
                "status": "flagged",
                "reason": "ClamAV detected malware.",
                "scanner": "clamdscan",
                "details": result.stdout.strip(),
            }

        return {
            "safe": False,
            "status": "failed",
            "reason": "ClamAV scan could not be completed.",
            "scanner": "clamdscan",
            "details": (
                result.stderr.strip()
                or result.stdout.strip()
                or "Unknown ClamAV error."
            ),
        }

    except FileNotFoundError:
        return {
            "safe": False,
            "status": "failed",
            "reason": "ClamAV scanner is not installed.",
            "scanner": "clamdscan",
        }

    except subprocess.TimeoutExpired:
        return {
            "safe": False,
            "status": "failed",
            "reason": "ClamAV scan timed out.",
            "scanner": "clamdscan",
        }

    except Exception as error:
        return {
            "safe": False,
            "status": "failed",
            "reason": "ClamAV scan failed unexpectedly.",
            "scanner": "clamdscan",
            "details": str(error),
        }

    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)


def _pdf_scan(file_bytes):
    if not file_bytes.startswith(b"%PDF-"):
        return {
            "safe": False,
            "status": "flagged",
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
            "status": "flagged",
            "reason": "Suspicious PDF features detected.",
            "markers": found,
        }

    return {
        "safe": True,
        "status": "safe",
        "reason": "Basic PDF security checks passed.",
        "markers": [],
    }


def _office_scan(file_bytes, file_type):
    if not file_bytes.startswith(b"PK\x03\x04"):
        return {
            "safe": False,
            "status": "flagged",
            "reason": (
                f"Invalid {file_type.upper()} "
                "container signature."
            ),
        }

    text = file_bytes[:2_000_000].decode(
        "latin-1",
        errors="ignore",
    )

    suspicious_markers = [
        "vbaProject.bin",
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
            "status": "flagged",
            "reason": (
                f"Suspicious {file_type.upper()} "
                "content detected."
            ),
            "markers": found,
        }

    return {
        "safe": True,
        "status": "safe",
        "reason": (
            f"Basic {file_type.upper()} "
            "security checks passed."
        ),
        "markers": [],
    }


def scan_document(file_bytes, file_type="pdf"):
    if not file_bytes:
        return {
            "safe": False,
            "status": "flagged",
            "reason": "Document is empty.",
        }

    if len(file_bytes) > MAX_FILE_SIZE:
        return {
            "safe": False,
            "status": "flagged",
            "reason": "Document exceeds maximum allowed size.",
        }

    clam_result = _clamav_scan(
        file_bytes,
        file_type,
    )

    if not clam_result["safe"]:
        return clam_result

    if file_type == "pdf":
        format_result = _pdf_scan(file_bytes)

    elif file_type in {"docx", "xlsx"}:
        format_result = _office_scan(
            file_bytes,
            file_type,
        )

    else:
        return {
            "safe": False,
            "status": "flagged",
            "reason": (
                f"Unsupported document type: {file_type}"
            ),
        }

    if not format_result["safe"]:
        return format_result

    return {
        "safe": True,
        "status": "safe",
        "reason": (
            "ClamAV and format-specific "
            "security checks passed."
        ),
        "scanner": "clamdscan",
        "markers": [],
    }
