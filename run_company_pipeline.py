import json
import re
from pathlib import Path

from document_processor import process_document
from microprix_client import MicroprixClient


OUTPUT_DIR = Path("output/company")


def safe_name(value):
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", value).strip("_") or "candidate"


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 70)
    print("MICROPRIX RESUME PIPELINE")
    print("=" * 70)

    client = MicroprixClient()

    print("\nLogging in...")

    try:
        client.login()
        print("Login successful.")
    except Exception as error:
        print("LOGIN FAILED")
        print(error)
        return

    print("\nFetching candidates...")

    try:
        candidates = client.list_candidates()
        print(f"Candidates received: {len(candidates)}")
    except Exception as error:
        print("CANDIDATE FETCH FAILED")
        print(error)
        return

    successful = 0
    failed = 0
    skipped = 0

    for index, candidate in enumerate(candidates, start=1):
        candidate_id = candidate.get("id")
        document_url = candidate.get("document_url")
        document_filename = candidate.get("document_filename")

        print(f"\nProcessing candidate #{index}")

        if not document_url:
            print("Skipped: no document_url")
            skipped += 1
            continue

        try:
            result = process_document(document_url)

            candidate_name = candidate.get("full_name") or f"candidate_{candidate_id}"
            output_name = safe_name(candidate_name)

            output_path = OUTPUT_DIR / f"{output_name}_{candidate_id}.json"

            with open(output_path, "w", encoding="utf-8") as file:
                json.dump(
                    {
                        "candidate_id": candidate_id,
                        "document_filename": document_filename,
                        "document_url": document_url,
                        "result": result,
                    },
                    file,
                    indent=2,
                    ensure_ascii=False,
                )

            print(f"Processed successfully: {output_path}")
            successful += 1

        except Exception as error:
            print(f"Processing failed: {error}")
            failed += 1

    print("\n" + "=" * 70)
    print("PIPELINE COMPLETE")
    print("=" * 70)
    print("Successful:", successful)
    print("Failed:", failed)
    print("Skipped:", skipped)


if __name__ == "__main__":
    main()
