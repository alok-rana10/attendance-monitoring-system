import re
from pathlib import Path

from sqlalchemy import text

from app.extensions import db

_QUERY_FILE = Path(__file__).resolve().parent.parent / "sql" / "management_queries.sql"
_QUERY_PATTERN = re.compile(
    r"(?ms)^-- query: ([a-z0-9_]+)\s*\r?\n(.*?)(?=^-- (?:query|view): |\Z)"
)


def load_queries(query_file):
    query_file = Path(query_file)
    query_text = query_file.read_text(encoding="utf-8")
    queries = {
        name: statement.strip().rstrip(";")
        for name, statement in _QUERY_PATTERN.findall(query_text)
    }
    if not queries:
        raise RuntimeError(f"No named queries were loaded from {query_file}.")
    return queries


QUERIES = load_queries(_QUERY_FILE)


def execute(name, parameters=None):
    try:
        statement = QUERIES[name]
    except KeyError as error:
        raise ValueError(f"Unknown SQL query: {name}") from error
    return db.session.execute(text(statement), parameters or {})


def fetch_one(name, parameters=None):
    result = execute(name, parameters)
    row = result.mappings().first()
    return dict(row) if row is not None else None


def fetch_all(name, parameters=None):
    return [dict(row) for row in execute(name, parameters).mappings().all()]
