import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Any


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
            except Exception as error:
                results.append({
                    "success": False,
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

    with ThreadPoolExecutor(
        max_workers=max_workers,
        thread_name_prefix="uploader",
    ) as executor:
        future_map = {
            executor.submit(upload_one, item): item
            for item in results
        }

        for future in as_completed(future_map):
            try:
                if future.result():
                    submitted += 1
            except Exception as error:
                item = future_map[future]
                print(
                    f"Upload failed for candidate "
                    f"{item['candidate'].get('id')}: {error}"
                )

    return submitted
