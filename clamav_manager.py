import subprocess
import tempfile
import time
from pathlib import Path


DATABASE_DIR = Path("/var/lib/clamav")

MAX_DATABASE_AGE_SECONDS = 7 * 24 * 60 * 60

# Give clamd enough time to initialize its socket/database.
START_TIMEOUT = 60

# Retry the readiness probe at this interval.
READY_POLL_SECONDS = 1


def _clamd_running():
    result = subprocess.run(
        ["pgrep", "-x", "clamd"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )

    return result.returncode == 0


def _clamd_ready():
    """
    A running clamd process is not enough.
    Actually perform a tiny scan to verify that clamdscan
    can communicate with the daemon.
    """
    if not _clamd_running():
        return False

    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            suffix=".txt",
            delete=False,
        ) as temp_file:
            temp_path = Path(temp_file.name)
            temp_file.write(b"clamd readiness check\n")

        temp_path.chmod(0o644)

        result = subprocess.run(
            [
                "clamdscan",
                "--no-summary",
                str(temp_path),
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )

        # 0 = clean
        # 1 = infected
        # Both mean clamd successfully accepted the scan.
        return result.returncode in {0, 1}

    except (
        FileNotFoundError,
        subprocess.TimeoutExpired,
        OSError,
    ):
        return False

    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)


def _database_files():
    return [
        path
        for path in DATABASE_DIR.glob("*")
        if path.is_file()
        and path.suffix.lower() in {
            ".cvd",
            ".cld",
        }
    ]


def database_is_stale():
    files = _database_files()

    if not files:
        return True

    newest_mtime = max(
        path.stat().st_mtime
        for path in files
    )

    return (
        time.time() - newest_mtime
        > MAX_DATABASE_AGE_SECONDS
    )


def update_database():
    commands = [
        ["freshclam"],
        ["sudo", "-n", "freshclam"],
    ]

    last_error = None

    for command in commands:
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=180,
                check=False,
            )

            if result.returncode == 0:
                return True

            last_error = (
                result.stderr.strip()
                or result.stdout.strip()
                or f"Exit code {result.returncode}"
            )

        except FileNotFoundError:
            last_error = (
                f"Command not found: {command[0]}"
            )

        except subprocess.TimeoutExpired:
            last_error = "freshclam timed out."

        except Exception as error:
            last_error = str(error)

    raise RuntimeError(
        f"ClamAV database update failed: {last_error}"
    )


def _wait_until_ready(timeout=START_TIMEOUT):
    deadline = time.time() + timeout

    while time.time() < deadline:
        if _clamd_ready():
            return True

        time.sleep(READY_POLL_SECONDS)

    return False


def start_clamd():
    # Already ready.
    if _clamd_ready():
        return

    commands = [
        ["clamd"],
        ["sudo", "-n", "clamd"],
    ]

    last_error = None

    for command in commands:
        # Avoid launching a second daemon if another attempt
        # became ready while we were checking.
        if _clamd_ready():
            return

        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )

            if _wait_until_ready():
                return

            # The process may have exited while we were waiting.
            poll_result = process.poll()

            if poll_result is not None:
                last_error = (
                    f"{command[0]} exited with code "
                    f"{poll_result} before becoming ready."
                )
            else:
                last_error = (
                    f"{command[0]} started, but clamd "
                    f"was not ready within {START_TIMEOUT} seconds."
                )

        except FileNotFoundError:
            last_error = (
                f"Command not found: {command[0]}"
            )

        except Exception as error:
            last_error = str(error)

    raise RuntimeError(
        f"Unable to start ClamAV daemon: {last_error}"
    )


def ensure_clamav_ready():
    if not DATABASE_DIR.exists():
        raise RuntimeError(
            "ClamAV database directory does not exist: "
            f"{DATABASE_DIR}"
        )

    if database_is_stale():
        update_database()

    start_clamd()

    if not _clamd_ready():
        raise RuntimeError(
            "ClamAV daemon is running but not accepting scans."
        )


if __name__ == "__main__":
    ensure_clamav_ready()
    print("ClamAV is ready.")
