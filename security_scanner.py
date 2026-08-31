import io
import subprocess
import tempfile
from pathlib import Path
from zipfile import BadZipFile, ZipFile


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


def _validate_pdf(file_bytes):
    if not file_bytes.startswith(b"%PDF-"):
        return {
            "safe": False,
            "status": "flagged",
            "reason": "Invalid PDF signature.",
        }

    try:
        import pymupdf

        document = pymupdf.open(
            stream=file_bytes,
            filetype="pdf",
        )

        page_count = document.page_count
        document.close()

        if page_count <= 0:
            return {
                "safe": False,
                "status": "flagged",
                "reason": "PDF contains no pages.",
            }

        return {
            "safe": True,
            "status": "safe",
            "reason": "PDF structure is valid.",
            "pages": page_count,
        }

    except Exception as error:
        return {
            "safe": False,
            "status": "flagged",
            "reason": "PDF could not be opened or parsed.",
            "details": str(error),
        }


def _validate_docx(file_bytes):
    if not file_bytes.startswith(b"PK\x03\x04"):
        return {
            "safe": False,
            "status": "flagged",
            "reason": "Invalid DOCX container signature.",
        }

    try:
        with ZipFile(io.BytesIO(file_bytes)) as archive:
            names = set(archive.namelist())

            required = {
                "[Content_Types].xml",
                "word/document.xml",
            }

            missing = required - names

            if missing:
                return {
                    "safe": False,
                    "status": "flagged",
                    "reason": "Invalid DOCX structure.",
                    "missing": sorted(missing),
                }

            if any(
                name.startswith("word/embeddings/")
                for name in names
            ):
                embedded = True
            else:
                embedded = False

            return {
                "safe": True,
                "status": "safe",
                "reason": "DOCX structure is valid.",
                "embedded_objects": embedded,
            }

    except BadZipFile as error:
        return {
            "safe": False,
            "status": "flagged",
            "reason": "DOCX is a corrupt ZIP container.",
            "details": str(error),
        }

    except Exception as error:
        return {
            "safe": False,
            "status": "flagged",
            "reason": "DOCX could not be validated.",
            "details": str(error),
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
            "reason": "Document exceeds the maximum allowed size.",
        }

    if file_type == "pdf":
        format_result = _validate_pdf(file_bytes)

    elif file_type == "docx":
        format_result = _validate_docx(file_bytes)

    else:
        return {
            "safe": False,
            "status": "flagged",
            "reason": f"Unsupported document type: {file_type}",
        }

    if not format_result["safe"]:
        return format_result

    clam_result = _clamav_scan(
        file_bytes,
        file_type,
    )

    if not clam_result["safe"]:
        return clam_result

    return {
        "safe": True,
        "status": "safe",
        "reason": (
            "Document structure and ClamAV "
            "security checks passed."
        ),
        "scanner": "clamdscan",
    }
