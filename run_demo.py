from pathlib import Path
import json

from document_cache import calculate_sha256, get_document_by_hash, save_document
from pdf_extractor import extract_text_from_pdf


PDF = Path("input_resumes/DhruvMathurResume.pdf")


def main():
    file_bytes = PDF.read_bytes()
    sha256 = calculate_sha256(file_bytes)

    print("Document:", PDF.name)
    print("SHA-256:", sha256)

    cached = get_document_by_hash(sha256)

    if cached:
        print("CACHE HIT")
        print("Stored status:", cached["status"])
        print("Cached result:", cached["result_json"])
        return

    print("CACHE MISS")
    text = extract_text_from_pdf(PDF)

    print("Extracted characters:", len(text))

    save_document(
        file_bytes=file_bytes,
        source_url="local://DhruvMathurResume.pdf",
        filename=PDF.name,
        status="extracted-test",
        result={"characters": len(text)},
    )

    print("Document stored in cache.")


if __name__ == "__main__":
    main()
