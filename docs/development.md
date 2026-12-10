# Local development setup

How to run this project on your laptop: Python environment, tests, lint, MySQL, and the web app.

## Prerequisites

- **Python 3.12 or newer**
- **MySQL** (the API stores members, tee times, and bookings there)

Confirm with `python3 --version`.

## 1. Create a virtual environment

From the root of the project:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

`.venv` is gitignored.

## 2. Install libraries

```bash
pip install -r requirements.txt
pip install -e .
```

The editable install (`-e .`) makes the `tee_time` package importable while you edit source under `src/tee_time/`.

## 3. Run tests

With the venv active, and MySQL running with the `tee_time_test` database from the next sections:

```bash
pytest
```

`pytest` runs the tests in `tests/`. Tests of `ClubStorage` use the `tee_time_test` database and leave the `tee_time` database from `.env` alone. Tests of `MemoryClubStore` keep their data in memory and do not connect.

## 4. Run the linter

```bash
ruff check src
```

Fix reported issues before you commit.

## 5. Configure `.env`

Create a gitignored `.env` in the project root:

```
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=tee_time
MYSQL_PASSWORD=tee_time
MYSQL_DATABASE=tee_time
```

`.env` holds the MySQL connection for the API. Keep it out of git. The pages do not read `.env`.

`ensure_settings()` in `src/tee_time/settings.py` loads that file and exits if `MYSQL_HOST`, `MYSQL_USER`, `MYSQL_PASSWORD`, or `MYSQL_DATABASE` is missing. `MYSQL_PORT` defaults to 3306.

In production the same code connects to Amazon RDS. There, `.env` has `MYSQL_SECRET_ID` instead of `MYSQL_USER` and `MYSQL_PASSWORD`, and `ensure_settings()` reads the user and password from that Secrets Manager secret. Leave `MYSQL_SECRET_ID` out of your laptop's `.env`; without it the app uses the values above and needs no AWS credentials. The same code runs in both places with no edits.

`ui/config.js` sets `DEPLOY_URL`. Replace `YOUR_DNS_NAME` with your hostname before you upload the pages. Local runs still call `http://127.0.0.1:5000`, because those pages are served from `127.0.0.1`.

## 6. Start MySQL

On macOS with Homebrew:

```bash
brew install mysql
brew services start mysql
```

Create the application database, a separate database for pytest, and a user. The app connects to `127.0.0.1` over TCP, so that account is separate from `localhost`:

```bash
mysql -u root <<'EOF'
CREATE DATABASE IF NOT EXISTS tee_time;
CREATE DATABASE IF NOT EXISTS tee_time_test;
CREATE USER IF NOT EXISTS 'tee_time'@'localhost' IDENTIFIED BY 'tee_time';
CREATE USER IF NOT EXISTS 'tee_time'@'127.0.0.1' IDENTIFIED BY 'tee_time';
GRANT ALL PRIVILEGES ON tee_time.* TO 'tee_time'@'localhost';
GRANT ALL PRIVILEGES ON tee_time.* TO 'tee_time'@'127.0.0.1';
GRANT ALL PRIVILEGES ON tee_time_test.* TO 'tee_time'@'localhost';
GRANT ALL PRIVILEGES ON tee_time_test.* TO 'tee_time'@'127.0.0.1';
FLUSH PRIVILEGES;
EOF
```



## 7. Create the tables

On startup, `launch()` in `src/tee_time/app.py` calls `ClubStorage.create_schema()`, which applies only the `CREATE TABLE` statements from `scripts/schema.sql` as `CREATE TABLE IF NOT EXISTS`. It does not run the `DROP TABLE` lines, so starting the app does not wipe an existing database.

To rebuild an empty database (this drops the tables):

```bash
mysql -u tee_time -ptee_time tee_time < scripts/schema.sql
```



## 8. Seed sample data

The app works with an empty database. Seed only if you want the sample roster.

After the tables exist, load `scripts/seed-data.sql` (twelve members, slots for Oct 7–13 2026, and bookings):

```bash
mysql -u tee_time -ptee_time tee_time < scripts/seed-data.sql
```

Running the inserts twice fails on primary keys. Reset by applying `schema.sql` (drops tables) and then `seed-data.sql` again:

```bash
mysql -u tee_time -ptee_time tee_time < scripts/schema.sql
mysql -u tee_time -ptee_time tee_time < scripts/seed-data.sql
```

The running app reads MySQL. Nothing in the repository loads `scripts/seed-data.sql` at startup.

## 9. Launch the API and the pages

With the venv active and MySQL running, start the API:

```bash
python -m tee_time.app
```

The API listens on port **5000**. A missing setting or unreachable database prints the error and exits with status 1. In a second terminal, from the project root, serve the pages:

```bash
python -m http.server 8080 --directory ui
```

Open [http://127.0.0.1:8080/](http://127.0.0.1:8080/).

Uploading those same files to S3 is in [Deploy the pages](deploy-s3.md).