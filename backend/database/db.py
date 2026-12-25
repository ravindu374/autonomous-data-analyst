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


DB_NAME = os.getenv("DB_NAME", "postgres")

DATABASE_URL = URL.create(
    "postgresql+psycopg2",
    username=_required("DB_USER"),
    password=_required("DB_PASSWORD"),
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=DB_NAME,
)


def index_name(base):
    """The name of a search index (Chroma collection or index file) for this
    database. The indexes built before Step 13 belong to the olist database and
    keep their plain names; any other database gets its own, e.g.
    columns_olist_scale, so switching DB_NAME never mixes two schemas."""
    return base if DB_NAME == "olist" else f"{base}_{DB_NAME}"

# Limits applied to every query the AI runs (see query_executor.py).
QUERY_TIMEOUT_MS = int(os.getenv("QUERY_TIMEOUT_MS", "10000"))
QUERY_MAX_ROWS = int(os.getenv("QUERY_MAX_ROWS", "1000"))

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
