"""Wait until MySQL answers and the members table exists (systemd ExecStartPre)."""

import argparse
import sys
import time

from tee_time.db import ClubStorage, DatabaseUnavailableError
from tee_time.settings import ensure_settings


def wait_for_mysql(storage: ClubStorage, timeout_seconds: int) -> None:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            storage.ping()
            return
        except DatabaseUnavailableError:
            time.sleep(1)
    raise TimeoutError(f"MySQL did not become ready within {timeout_seconds}s.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Wait until MySQL answers and the members table exists."
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=60,
        help="Seconds to wait before failing (default: 60).",
    )
    args = parser.parse_args()

    try:
        settings = ensure_settings()
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        sys.exit(1)

    storage = ClubStorage(
        host=settings["MYSQL_HOST"],
        port=int(settings["MYSQL_PORT"]),
        user=settings["MYSQL_USER"],
        password=settings["MYSQL_PASSWORD"],
        database=settings["MYSQL_DATABASE"],
    )
    try:
        wait_for_mysql(storage, args.timeout)
    except TimeoutError as exc:
        print(f"{exc} (host {settings['MYSQL_HOST']!r})", file=sys.stderr)
        sys.exit(1)

    print("MySQL is ready.")


if __name__ == "__main__":
    main()
