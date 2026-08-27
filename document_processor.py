import hashlib
import tempfile
from pathlib import Path

from ai_extractor import extract_resume_data
from document_cache import get_document_by_hash, save_document
from document_text_extractor import extract_text
from security_scanner import scan_document
from pipeline_errors import DocumentFlaggedError


def process_document_bytes(
    file_bytes,
    source_url=None,
    filename="document",
    file_type="pdf",
):
    sha256 = hashlib.sha256(file_bytes).hexdigest()

    cached = get_document_by_hash(sha256)

    if cached and cached["status"] == "processed":
        print("Cache hit: reusing processed result.")
        return cached["result_json"]

    if file_type not in {"pdf", "docx"}:
        raise ValueError(
            f"Unsupported document type for current parser: {file_type}"
        )

    security_result = scan_document(
        file_bytes,
        file_type,
    )

    if not security_result["safe"]:
        security_status = security_result.get(
            "status",
            "failed",
        )

        cache_status = (
            "flagged"
            if security_status == "flagged"
            else "failed"
        )

        save_document(
            file_bytes=file_bytes,
            source_url=source_url,
            filename=filename,
            status=cache_status,
            result=security_result,
        )

        message = (
            f"Document {cache_status}: "
            f"{security_result['reason']}"
        )

        if cache_status == "flagged":
            raise DocumentFlaggedError(message)

        raise RuntimeError(message)

    print("Security checks passed.")
    print("New document. Processing...")

    temp_path = None

    try:
        suffix = ".pdf" if file_type == "pdf" else ".docx"

        with tempfile.NamedTemporaryFile(
            suffix=suffix,
            delete=False,
        ) as temp_file:
            temp_path = Path(temp_file.name)
            temp_file.write(file_bytes)

        text = extract_text(temp_path, file_type)

        if not text.strip():
            raise ValueError(
                "No text could be extracted from document."
            )

        result = extract_resume_data(text)

        save_document(
            file_bytes=file_bytes,
            source_url=source_url,
            filename=filename,
            status="processed",
            result=result,
        )

        return result

    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)


def process_document(url):
    from document_fetcher import download_document

    document = download_document(url)

    return process_document_bytes(
        file_bytes=document["bytes"],
        source_url=url,
        filename=Path(url).name or "document",
        file_type=document["file_type"],
    )
