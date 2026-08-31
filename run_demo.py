import json
from pathlib import Path

from document_processor import process_document_bytes


PDF = Path("input_resumes/DhruvMathurResume.pdf")


def main():
    print("=" * 60)
    print("RESUME PARSER DEMO")
    print("=" * 60)

    print("Document:", PDF.name)

    file_bytes = PDF.read_bytes()

    print("File size:", len(file_bytes), "bytes")
    print("Starting processing...")

    result = process_document_bytes(
        file_bytes=file_bytes,
        source_url="local://DhruvMathurResume.pdf",
        filename=PDF.name,
        file_type="pdf",
    )

    print("Processing complete.")
    print("Top-level fields:", len(result))

    print("\nParsed resume:")
    print(
        json.dumps(
            result,
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
