"""Tests for the SQL clean-up in services/sql_generator.py (bugs B2 and B8).
Run from the backend folder:
    .\\venv\\Scripts\\python.exe -m pytest tests eval -q
"""
from services.sql_generator import extract_sql, validate_sql


def test_sql_fence():
    assert extract_sql("Here:\n```sql\nSELECT 1 FROM orders;\n```\nDone.") == "SELECT 1 FROM orders;"


def test_plain_fence_no_longer_keeps_the_closing_backticks():
    assert extract_sql("```\nSELECT 1 FROM orders;\n```") == "SELECT 1 FROM orders;"


def test_explanation_after_the_sql_is_dropped():
    # The q79 answer from Baseline A: SQL, a closing fence, then an explanation.
    text = "SELECT COUNT(*)\nFROM orders\nWHERE x > 1000;\n```\nThis query uses a subquery."
    assert extract_sql(text) == "SELECT COUNT(*)\nFROM orders\nWHERE x > 1000;"


def test_explanation_before_the_sql_is_dropped():
    assert extract_sql("Sure! Here is the query:\nSELECT 1 FROM orders") == "SELECT 1 FROM orders"


def test_with_queries_are_kept():
    assert extract_sql("WITH t AS (SELECT 1)\nSELECT * FROM t;") == "WITH t AS (SELECT 1)\nSELECT * FROM t;"


def test_empty_sql_stays_empty():
    assert validate_sql("", ["payments"]) == ""


def test_missing_from_is_still_added():
    assert validate_sql("SELECT COUNT(*)", ["orders"]) == "SELECT COUNT(*) FROM orders"
