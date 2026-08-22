import tempfile
from pathlib import Path

from ai_extractor import extract_resume_data
from document_cache import get_document_by_hash, save_document
from document_fetcher import download_document
from pdf_extractor import extract_text_from_pdf
from security_scanner import scan_document


def process_document(url):
    file_bytes, sha256 = download_document(url)

    cached = get_document_by_hash(sha256)

    if cached and cached["status"] == "processed":
        print("Document already processed. Reusing cached result.")
        return cached["result_json"]

    security_result = scan_document(file_bytes)

    if not security_result["safe"]:
        save_document(
            file_bytes=file_bytes,
            source_url=url,
            filename=Path(url).name or "document.pdf",
            status="blocked",
            result=security_result,
        )

        raise ValueError(
            f"Document blocked: {security_result['reason']}"
        )

    print("Security checks passed.")
    print("New document. Processing...")

    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            suffix=".pdf",
            delete=False,
        ) as temp_file:
            temp_path = Path(temp_file.name)
            temp_file.write(file_bytes)

        text = extract_text_from_pdf(temp_path)

        if not text.strip():
            raise ValueError(
                "No text could be extracted from PDF."
            )

        result = extract_resume_data(text)

        save_document(
            file_bytes=file_bytes,
            source_url=url,
            filename=Path(url).name or "document.pdf",
            status="processed",
            result=result,
        )

        return result

    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)
