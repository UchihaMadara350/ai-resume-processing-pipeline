import json
import re
from pathlib import Path

from document_cache import get_document_by_hash
from document_fetcher import download_document
from document_processor import process_document_bytes
from excel_exporter import export_resume_to_excel
from microprix_client import MicroprixClient
from microprix_submitter import MicroprixSubmitter


OUTPUT_DIR = Path("output/company")


def safe_name(value):
    cleaned = re.sub(
        r"[^a-zA-Z0-9_-]+",
        "_",
        str(value or ""),
    ).strip("_")

    return cleaned or "candidate"


def make_output_paths(candidate):
    candidate_id = candidate.get("id", "unknown")
    name = safe_name(candidate.get("full_name", "candidate"))

    json_path = OUTPUT_DIR / f"{name}_{candidate_id}.json"
    excel_path = OUTPUT_DIR / f"{name}_{candidate_id}.xlsx"

    return json_path, excel_path


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 70)
    print("MICROPRIX RESUME PIPELINE")
    print("=" * 70)

    client = MicroprixClient()
    submitter = MicroprixSubmitter(client)

    print("\nLogging in...")

    try:
        client.login()
        print("Login: OK")
    except Exception as error:
        print("LOGIN FAILED")
        print(error)
        return 1

    print("\nFetching candidates...")

    try:
        candidates = client.list_all_candidates()
        print(f"Candidates found: {len(candidates)}")
    except Exception as error:
        print("CANDIDATE FETCH FAILED")
        print(error)
        return 1

    successful = 0
    reused = 0
    skipped = 0
    failed = 0
    submitted = 0

    for index, candidate in enumerate(candidates, start=1):
        candidate_id = candidate.get("id")
        document_url = candidate.get("document_url")
        document_filename = candidate.get("document_filename")

        print("\n" + "-" * 70)
        print(f"Candidate {index}/{len(candidates)}")
        print(f"Candidate ID: {candidate_id}")
        print(f"Document: {document_filename or 'unknown'}")

        if not document_url:
            print("Skipped: no document URL.")
            skipped += 1
            continue

        try:
            # Download once so we can perform a true content-hash lookup.
            document = download_document(document_url)
            file_bytes = document["bytes"]
            sha256 = document["sha256"]
            file_type = document["file_type"]

            print(f"Document type: {file_type}")
            print(f"Document hash: {sha256[:12]}...")

            cached = get_document_by_hash(sha256)

            if cached and cached["status"] == "processed":
                print("Cache hit: reusing processed result.")
                result = cached["result_json"]
                reused += 1

            else:
                print("Cache miss: processing document...")

                # process_document will download/validate/process the same
                # document and persist its result.
                result = process_document_bytes(
                    file_bytes=file_bytes,
                    source_url=document_url,
                    filename=document_filename or "document",
                    file_type=file_type,
                )

                successful += 1

            json_path, excel_path = make_output_paths(candidate)

            with json_path.open(
                "w",
                encoding="utf-8",
            ) as file:
                json.dump(
                    result,
                    file,
                    indent=2,
                    ensure_ascii=False,
                )

            export_resume_to_excel(
                result,
                excel_path,
            )

            print(f"JSON saved:  {json_path}")
            print(f"Excel saved: {excel_path}")

            # POST-BACK
            submission = submitter.submit(
                candidate_id=candidate_id,
                result=result,
                excel_path=excel_path,
            )

            if submission.get("submitted"):
                submitted += 1
                print("POST-BACK: success")

        except Exception as error:
            failed += 1
            print(f"FAILED: {error}")
            continue

    print("\n" + "=" * 70)
    print("PIPELINE COMPLETE")
    print("=" * 70)
    print(f"Newly processed: {successful}")
    print(f"Cache reused:    {reused}")
    print(f"Skipped:         {skipped}")
    print(f"Failed:          {failed}")
    print(f"Posted back:     {submitted}")
    print("=" * 70)

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
