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
from pipeline_errors import DocumentFlaggedError
from job_status import get_job_status, set_job_status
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
        candidate_id = candidate.get("id")
        document_url = candidate.get("document_url")
        document_filename = candidate.get("document_filename")
        sha256 = None

        if not document_url:
            set_job_status(
                candidate_id=candidate_id,
                status="failed",
                filename=document_filename,
                last_error="No document URL.",
            )

            return {
                "success": False,
                "status": "failed",
                "candidate": candidate,
                "error": "No document URL.",
            }

        set_job_status(
            candidate_id=candidate_id,
            status="processing",
            filename=document_filename,
        )

        print(
            f"[PROCESS] Candidate {candidate_id}: "
            f"{document_filename or 'unknown'}"
        )

        try:
            document = download_document(document_url)

            file_bytes = document["bytes"]
            sha256 = document["sha256"]
            file_type = document["file_type"]

            set_job_status(
                candidate_id=candidate_id,
                status="processing",
                document_hash=sha256,
                filename=document_filename,
            )

            lock = lock_manager.get_lock(sha256)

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

            set_job_status(
                candidate_id=candidate_id,
                status="processed",
                document_hash=sha256,
                filename=document_filename,
            )

            print(
                f"[DONE] Candidate {candidate_id}"
            )

            return {
                "success": True,
                "status": "processed",
                "candidate": candidate,
                "result": result,
                "json_path": None,
                "excel_path": None,
                "reused": reused,
            }

        except DocumentFlaggedError as error:
            set_job_status(
                candidate_id=candidate_id,
                status="flagged",
                document_hash=sha256,
                filename=document_filename,
                reason=str(error),
            )
            raise

        except Exception as error:
            set_job_status(
                candidate_id=candidate_id,
                status="failed",
                document_hash=sha256,
                filename=document_filename,
                last_error=str(error),
            )
            raise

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

    jobs_to_process = []

    queued_count = 0
    skipped_processed = 0
    skipped_flagged = 0
    skipped_uploaded = 0
    retried_failed = 0
    recovered_processing = 0

    for candidate in candidates:
        candidate_id = candidate.get("id")
        filename = candidate.get("document_filename")

        existing = get_job_status(candidate_id)

        if existing is None:
            set_job_status(
                candidate_id=candidate_id,
                status="queued",
                filename=filename,
            )

            jobs_to_process.append(candidate)
            queued_count += 1
            continue

        status = existing["status"]

        if status == "processed":
            print(
                f"[RESUME] Candidate {candidate_id}: "
                "already processed, skipping."
            )
            skipped_processed += 1
            continue

        if status == "flagged":
            print(
                f"[RESUME] Candidate {candidate_id}: "
                "already flagged, skipping."
            )
            skipped_flagged += 1
            continue

        if status == "uploaded":
            print(
                f"[RESUME] Candidate {candidate_id}: "
                "already uploaded, skipping."
            )
            skipped_uploaded += 1
            continue

        if status == "failed":
            print(
                f"[RESUME] Candidate {candidate_id}: "
                "retrying failed job."
            )

            set_job_status(
                candidate_id=candidate_id,
                status="queued",
                document_hash=existing.get("document_hash"),
                filename=filename or existing.get("filename"),
                reason=None,
                last_error=None,
            )

            jobs_to_process.append(candidate)
            retried_failed += 1
            continue

        if status == "processing":
            print(
                f"[RESUME] Candidate {candidate_id}: "
                "recovering interrupted job."
            )

            set_job_status(
                candidate_id=candidate_id,
                status="queued",
                document_hash=existing.get("document_hash"),
                filename=filename or existing.get("filename"),
                reason=None,
                last_error=None,
            )

            jobs_to_process.append(candidate)
            recovered_processing += 1
            continue

        # Unknown status: treat it as retryable rather than silently
        # dropping the candidate.
        print(
            f"[RESUME] Candidate {candidate_id}: "
            f"unknown status '{status}', retrying."
        )

        set_job_status(
            candidate_id=candidate_id,
            status="queued",
            document_hash=existing.get("document_hash"),
            filename=filename or existing.get("filename"),
            reason=None,
            last_error=None,
        )

        jobs_to_process.append(candidate)
        retried_failed += 1

    print("\nQueue summary.")
    print(f"Newly queued:       {queued_count}")
    print(f"Already processed:  {skipped_processed}")
    print(f"Already flagged:    {skipped_flagged}")
    print(f"Already uploaded:   {skipped_uploaded}")
    print(f"Retried failed:     {retried_failed}")
    print(f"Recovered jobs:     {recovered_processing}")

    print(
        f"Jobs to process:    {len(jobs_to_process)}"
    )

    print("\nStarting processing workers...")

    processed_results = process_jobs(
        jobs_to_process,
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
        and item.get("status") == "failed"
    )

    flagged = sum(
        1
        for item in processed_results
        if item.get("status") == "flagged"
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
