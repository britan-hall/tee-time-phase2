"""Write .env from the instance tagged tee-time-role=db."""

from pathlib import Path

from tagged_private_ips import get_ips_for_role

# Matches the account deploy/userdata-db.sh creates.
DOTENV = """\
MYSQL_HOST={db_ip}
MYSQL_PORT=3306
MYSQL_USER=tee_time
MYSQL_PASSWORD=tee_time
MYSQL_DATABASE=tee_time
"""


def main() -> None:
    db_ip = get_ips_for_role("db", 1)[0]
    Path(".env").write_text(DOTENV.format(db_ip=db_ip), encoding="utf-8")
    print("Wrote .env")


if __name__ == "__main__":
    main()
