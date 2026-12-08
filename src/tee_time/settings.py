"""Load .env and require the MySQL connection settings.

Two ways to supply the database user and password:

* Development: MYSQL_USER and MYSQL_PASSWORD are written in .env.
* Production (RDS): MYSQL_SECRET_ID names a Secrets Manager secret that
  holds {"username": ..., "password": ...}. The password is never written
  to disk. The EC2 instance profile (LabInstanceProfile) lets the instance
  read the secret.
"""

import json
import os

from dotenv import load_dotenv

ALWAYS_REQUIRED = ("MYSQL_HOST", "MYSQL_DATABASE")
CREDENTIAL_SETTINGS = ("MYSQL_USER", "MYSQL_PASSWORD")
DEFAULT_PORT = "3306"


def ensure_settings() -> dict[str, str]:
    """Load .env (if present) and require the MySQL connection settings.

    MYSQL_PORT defaults to 3306 when it is omitted. When MYSQL_SECRET_ID is
    set, the user and password come from that Secrets Manager secret instead
    of MYSQL_USER and MYSQL_PASSWORD.

    Returns a dict of MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD,
    and MYSQL_DATABASE. If this returns, every setting is set.

    Raises RuntimeError if a required setting is missing or the secret
    cannot be read.
    """
    load_dotenv()
    secret_id = os.environ.get("MYSQL_SECRET_ID")
    required = ALWAYS_REQUIRED if secret_id else ALWAYS_REQUIRED + CREDENTIAL_SETTINGS
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError(
            "Missing required settings in the environment / .env: "
            + ", ".join(missing)
        )
    if secret_id:
        user, password = fetch_secret(secret_id)
    else:
        user, password = os.environ["MYSQL_USER"], os.environ["MYSQL_PASSWORD"]
    return {
        "MYSQL_HOST": os.environ["MYSQL_HOST"],
        "MYSQL_PORT": os.environ.get("MYSQL_PORT") or DEFAULT_PORT,
        "MYSQL_USER": user,
        "MYSQL_PASSWORD": password,
        "MYSQL_DATABASE": os.environ["MYSQL_DATABASE"],
    }


def fetch_secret(secret_id: str) -> tuple[str, str]:
    """Return (username, password) from a Secrets Manager secret.

    boto3 finds the region in AWS_DEFAULT_REGION and the credentials in the
    instance profile. It is imported here so development without a secret
    does not need AWS credentials.

    Raises RuntimeError when the secret cannot be read or is missing a key.
    """
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError

    try:
        response = boto3.client("secretsmanager").get_secret_value(SecretId=secret_id)
        secret = json.loads(response["SecretString"])
        return secret["username"], secret["password"]
    except (BotoCoreError, ClientError, KeyError, ValueError) as exc:
        raise RuntimeError(f"Could not read database secret {secret_id}: {exc}") from exc