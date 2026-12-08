import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

# Load backend/.env for local runs. Variables already set in the environment
# (e.g. by docker-compose) take priority over the file.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            f"{name} is not set. Copy backend/.env.example to backend/.env and fill it in."
        )
    return value


DATABASE_URL = URL.create(
    "postgresql+psycopg2",
    username=_required("DB_USER"),
    password=_required("DB_PASSWORD"),
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME", "postgres"),
)

# Limits applied to every query the AI runs (see query_executor.py).
QUERY_TIMEOUT_MS = int(os.getenv("QUERY_TIMEOUT_MS", "10000"))
QUERY_MAX_ROWS = int(os.getenv("QUERY_MAX_ROWS", "1000"))

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
