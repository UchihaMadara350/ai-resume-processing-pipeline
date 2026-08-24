import json
import os
import re
from pathlib import Path

from document_cache import get_document_by_hash
from document_fetcher import download_document
from document_processor import process_document_bytes
from excel_exporter import export_resume_to_excel
from microprix_client import MicroprixClient
from microprix_submitter import MicroprixSubmitter
from pipeline_workers import (
    DocumentLockManager,
    process_jobs,
    upload_results,
)


OUTPUT_DIR = Path("output/company")

PROCESS_WORKERS = 5
UPLOAD_WORKERS = 3

EXPORT_EXCEL = os.getenv("EXPORT_EXCEL", "false").lower() == "true"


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

    return (
        OUTPUT_DIR / f"{name}_{candidate_id}.json",
        OUTPUT_DIR / f"{name}_{candidate_id}.xlsx",
    )


def build_processor(client, lock_manager):
    def process_one(candidate):
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        candidate_id = candidate.get("id")
        document_url = candidate.get("document_url")
        document_filename = candidate.get("document_filename")

        if not document_url:
            return {
                "success": False,
                "candidate": candidate,
                "skipped": True,
                "error": "No document URL.",
            }

        print(
            f"[PROCESS] Candidate {candidate_id}: "
            f"{document_filename or 'unknown'}"
        )

        document = download_document(document_url)

        file_bytes = document["bytes"]
        sha256 = document["sha256"]
        file_type = document["file_type"]

        lock = lock_manager.get_lock(sha256)

        # Only one worker can process a given document hash at a time.
        with lock:
            cached = get_document_by_hash(sha256)

            if cached and cached["status"] == "processed":
                print(
                    f"[CACHE] Candidate {candidate_id}: "
                    "reusing processed result."
                )

                result = cached["result_json"]
                reused = True

            else:
                print(
                    f"[AI] Candidate {candidate_id}: "
                    f"processing {file_type}"
                )

                result = process_document_bytes(
                    file_bytes=file_bytes,
                    source_url=document_url,
                    filename=document_filename or "document",
                    file_type=file_type,
                )

                reused = False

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

        if EXPORT_EXCEL:
            export_resume_to_excel(
                result,
                excel_path,
            )
            print(f"[EXCEL] Candidate {candidate_id}: saved")
        else:
            excel_path = None

        print(
            f"[DONE] Candidate {candidate_id}"
        )

        return {
            "success": True,
            "candidate": candidate,
            "result": result,
            "json_path": json_path,
            "excel_path": excel_path,
            "reused": reused,
        }

    return process_one


def build_uploader(submitter):
    def upload_one(item):
        if not item.get("success"):
            return False

        candidate = item["candidate"]

        submission = submitter.submit(
            candidate_id=candidate.get("id"),
            result=item["result"],
            excel_path=item["excel_path"],
        )

        if submission.get("submitted"):
            print(
                f"[UPLOAD] Candidate {candidate.get('id')}: success"
            )
            return True

        return False

    return upload_one


def main():
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("=" * 70)
    print("MICROPRIX RESUME PIPELINE")
    print("=" * 70)
    print(
        f"Processing workers: {PROCESS_WORKERS}"
    )
    print(
        f"Upload workers: {UPLOAD_WORKERS}"
    )

    client = MicroprixClient()
    submitter = MicroprixSubmitter(client)
    lock_manager = DocumentLockManager()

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
        print(
            f"Candidates found: {len(candidates)}"
        )
    except Exception as error:
        print("CANDIDATE FETCH FAILED")
        print(error)
        return 1

    processor = build_processor(
        client,
        lock_manager,
    )

    print("\nStarting processing workers...")

    processed_results = process_jobs(
        candidates,
        processor,
        max_workers=PROCESS_WORKERS,
    )

    successful = sum(
        1
        for item in processed_results
        if item.get("success")
    )

    failed = sum(
        1
        for item in processed_results
        if not item.get("success")
    )

    reused = sum(
        1
        for item in processed_results
        if item.get("success")
        and item.get("reused")
    )

    new_processing = successful - reused

    print("\nProcessing complete.")
    print(
        f"Successful: {successful}"
    )
    print(
        f"Newly processed: {new_processing}"
    )
    print(
        f"Cache reused: {reused}"
    )
    print(
        f"Failed: {failed}"
    )

    print("\nStarting upload workers...")

    uploader = build_uploader(
        submitter
    )

    submitted = upload_results(
        processed_results,
        uploader,
        max_workers=UPLOAD_WORKERS,
    )

    print("\n" + "=" * 70)
    print("PIPELINE COMPLETE")
    print("=" * 70)
    print(
        f"Candidates:      {len(candidates)}"
    )
    print(
        f"Successful:      {successful}"
    )
    print(
        f"Newly processed: {new_processing}"
    )
    print(
        f"Cache reused:    {reused}"
    )
    print(
        f"Failed:          {failed}"
    )
    print(
        f"Uploaded:        {submitted}"
    )
    print("=" * 70)

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
