"""Run the local mock stack using the Windows PostgreSQL environment."""

import os
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile
from time import monotonic, sleep
from urllib.request import urlopen

import psycopg
from dotenv import dotenv_values
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo


ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".hcm-local"
PG_BIN = RUNTIME / "postgresql" / "Library" / "bin"
PG_DATA = RUNTIME / "data"
HOST = "127.0.0.1"
DB_PORT = 55432
SERVICES = (
    ("mock_server.main:app", 8001, "/openapi.json"),
    ("app.main:app", 8000, "/health"),
    ("dashboard.main:app", 8080, "/login"),
)


def database_settings() -> tuple[str, dict[str, str]]:
    database_url = dotenv_values(ROOT / ".env").get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("Set DATABASE_URL in .env using .env.example as a guide.")
    settings = conninfo_to_dict(database_url)
    if not all(settings.get(key) for key in ("user", "password", "dbname")):
        raise RuntimeError("DATABASE_URL must include the local user, password, and database name.")
    name = settings.pop("dbname")
    return name, {
        "host": HOST,
        "port": str(DB_PORT),
        "user": settings["user"],
        "password": settings["password"],
    }


def initialize_database(user: str, password: str, env: dict[str, str]) -> None:
    if (PG_DATA / "PG_VERSION").is_file():
        return
    with NamedTemporaryFile(dir=RUNTIME, delete=False) as password_file:
        password_file.write(password.encode("utf-8") + b"\n")
    password_path = Path(password_file.name)
    try:
        subprocess.run(
            [
                PG_BIN / "initdb.exe", "-D", PG_DATA, "--username", user,
                "--pwfile", password_path, "--auth=scram-sha-256", "--encoding=UTF8",
            ],
            cwd=ROOT, env=env, check=True,
        )
    finally:
        password_path.unlink(missing_ok=True)


def wait_for_service(process: subprocess.Popen, url: str) -> None:
    deadline = monotonic() + 20
    while monotonic() < deadline and process.poll() is None:
        try:
            with urlopen(url, timeout=1):
                return
        except OSError:
            sleep(0.25)
    raise RuntimeError(f"Service did not start at {url}. See the output above.")


def main() -> int:
    if os.name != "nt" or not (PG_BIN / "pg_ctl.exe").is_file():
        raise RuntimeError("Set up the Windows PostgreSQL environment described in README.md.")

    database, settings = database_settings()
    env = {
        **os.environ,
        "PATH": f"{PG_BIN}{os.pathsep}{os.environ['PATH']}",
        "DATABASE_URL": make_conninfo(**settings, dbname=database),
        "DATA_MODE": "mock",
        "BACKEND_BASE_URL": f"http://{HOST}:8001",
        "AGENT_API_URL": f"http://{HOST}:8000",
        "DASHBOARD_ORIGIN": f"http://{HOST}:8080",
        "DASHBOARD_COOKIE_SECURE": "false",
    }
    initialize_database(settings["user"], settings["password"], env)

    pg_ctl = [PG_BIN / "pg_ctl.exe", "-D", PG_DATA]
    processes = []
    database_started = False
    try:
        subprocess.run(
            [*pg_ctl, "-l", RUNTIME / "postgresql.log", "-o", f"-h {HOST} -p {DB_PORT}", "-w", "start"],
            cwd=ROOT, env=env, check=True,
        )
        database_started = True
        with psycopg.connect(**settings, dbname="postgres", autocommit=True) as connection:
            existing_database = connection.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", (database,)
            ).fetchone()
            if existing_database is None:
                connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database)))

        subprocess.run([sys.executable, "-m", "scripts.migrate"], cwd=ROOT, env=env, check=True)

        for app, port, path in SERVICES:
            process = subprocess.Popen(
                [
                    sys.executable, "-m", "uvicorn", app, "--host", HOST,
                    "--port", str(port), "--loop", "asyncio:SelectorEventLoop",
                ],
                cwd=ROOT, env=env, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
            )
            processes.append(process)
            wait_for_service(process, f"http://{HOST}:{port}{path}")

        print(f"Dashboard ready at http://{HOST}:8080/login (Ctrl+C to stop).", flush=True)
        while all(process.poll() is None for process in processes):
            sleep(1)
        raise RuntimeError("A local service stopped. See the output above.")
    except KeyboardInterrupt:
        return 0
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
                process.wait()
        if database_started and (PG_DATA / "postmaster.pid").is_file():
            subprocess.run([*pg_ctl, "-m", "fast", "-w", "stop"], cwd=ROOT, env=env, check=False)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, psycopg.Error, subprocess.CalledProcessError) as error:
        sys.exit(f"Startup failed: {error}")
