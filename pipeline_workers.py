import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Any

from pipeline_errors import DocumentFlaggedError


@dataclass
class ProcessingResult:
    candidate: dict
    result: dict
    json_path: Any
    excel_path: Any
    reused: bool


class DocumentLockManager:
    def __init__(self):
        self._locks = {}
        self._manager_lock = threading.Lock()

    def get_lock(self, sha256):
        with self._manager_lock:
            lock = self._locks.get(sha256)

            if lock is None:
                lock = threading.Lock()
                self._locks[sha256] = lock

            return lock


def process_jobs(
    jobs,
    process_one,
    max_workers=5,
):
    results = []

    with ThreadPoolExecutor(
        max_workers=max_workers,
        thread_name_prefix="processor",
    ) as executor:
        future_map = {
            executor.submit(process_one, job): job
            for job in jobs
        }

        for future in as_completed(future_map):
            job = future_map[future]

            try:
                results.append(
                    future.result()
                )

            except DocumentFlaggedError as error:
                results.append({
                    "success": False,
                    "status": "flagged",
                    "candidate": job,
                    "error": str(error),
                })

            except Exception as error:
                results.append({
                    "success": False,
                    "status": "failed",
                    "candidate": job,
                    "error": str(error),
                })

    return results


def upload_results(
    results,
    upload_one,
    max_workers=3,
):
    submitted = 0

    uploadable = [
        item
        for item in results
        if item.get("success")
        and item.get("status", "processed") == "processed"
    ]

    with ThreadPoolExecutor(
        max_workers=max_workers,
        thread_name_prefix="uploader",
    ) as executor:
        future_map = {
            executor.submit(
                upload_one,
                item,
            ): item
            for item in uploadable
        }

        for future in as_completed(future_map):
            item = future_map[future]

            try:
                if future.result():
                    submitted += 1

            except Exception as error:
                print(
                    f"Upload failed for candidate "
                    f"{item['candidate'].get('id')}: {error}"
                )

    return submitted
