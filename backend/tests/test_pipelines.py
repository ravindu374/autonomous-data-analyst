"""Step 14: the pipeline switch behind /ask-database and the trace the UI is shown.

Fake pipelines stand in for the real ones, so no model, Chroma or database is needed."""
import sys
from types import SimpleNamespace

import pytest

import services
from services import pipelines
from services.chess import pipeline as chess_pipeline

TRACE = {  # shaped like a real CHESS trace (q32 in eval/results/chess_v2.json), shortened
    "keywords": ["total item price", "delivered orders", "seller state"],
    "hints": ["orders.order_status = 'delivered'", "order_reviews.review_comment_title = 'Otimo seller'"],
    "free_filter": {"tables": ["order_items", "orders", "sellers", "order_reviews"],
                    "columns": ["order_items.price", "orders.order_status", "sellers.seller_state",
                                "order_reviews.review_comment_title", "orders.order_id"]},
    "selected": {"tables": ["order_items", "orders", "sellers"],
                 "columns": ["order_items.price", "orders.order_status", "sellers.seller_state"],
                 "hints": ["orders.order_status = 'delivered'"], "reasoning": "Join orders to items and sellers.",
                 "fallback": False},
    "attempts": [{"sql": "SELECT 1", "problem": "missing FROM-clause entry", "reasoning": "r", "wide_schema_next": False},
                 {"sql": "SELECT 2", "problem": None, "reasoning": "r", "wide_schema_next": False}],
    "candidates": [{"sql": "SELECT 2"}],
    "vote": {"winner": 0, "groups": []},
    "seconds": {"keywords": 3.4, "values": 0.04, "select": 6.1, "write": 11.9, "vote": 0.0},
    "schema_chars": 900,
}
GRAPH = SimpleNamespace(columns={"orders": {"order_id": "", "order_status": ""}, "order_items": {"price": ""},
                                 "sellers": {"seller_state": ""}})


@pytest.fixture
def fake_chess(monkeypatch):
    calls = []

    def answer_question(question, explain=False, **_):
        calls.append((question, explain))
        return {"tables": TRACE["selected"]["tables"], "sql": "SELECT 2", "result": {"columns": ["n"], "rows": [[1]]},
                "explanation": "One row.", "trace": TRACE, "candidates": [{"result": {}}]}

    monkeypatch.setattr(chess_pipeline, "answer_question", answer_question)
    monkeypatch.setattr(chess_pipeline, "graph", lambda: GRAPH)
    return calls


def test_default_is_a_known_pipeline():
    assert pipelines.DEFAULT in pipelines.PIPELINES


def test_chess_answer_carries_a_trace_for_the_ui(fake_chess):
    out = pipelines.answer("Total item price of delivered orders per seller state?", "chess")
    assert fake_chess == [("Total item price of delivered orders per seller state?", True)]  # with a summary
    assert out["pipeline"] == "chess" and out["sql"] == "SELECT 2" and out["explanation"] == "One row."
    assert "candidates" not in out  # full candidate results stay on the server
    t = out["trace"]
    assert t["keywords"] == TRACE["keywords"]
    assert t["values"] == [{"hint": TRACE["hints"][0], "kept": True}, {"hint": TRACE["hints"][1], "kept": False}]
    assert t["schema"]["total_tables"] == 3 and t["schema"]["total_columns"] == 4
    assert (t["schema"]["shortlist_tables"], t["schema"]["shortlist_columns"]) == (4, 5)
    assert t["schema"]["columns"] == TRACE["selected"]["columns"]
    assert t["attempts"] == [{"sql": "SELECT 1", "problem": "missing FROM-clause entry"},
                             {"sql": "SELECT 2", "problem": None}]
    assert t["seconds"] == TRACE["seconds"]


def test_classic_answer_has_no_trace(monkeypatch):
    fake = SimpleNamespace(answer_question=lambda q: {"tables": ["orders"], "sql": "SELECT 1",
                                                      "result": {"rows": []}, "explanation": "x"})
    monkeypatch.setitem(sys.modules, "services.classic_pipeline", fake)
    monkeypatch.setattr(services, "classic_pipeline", fake, raising=False)
    out = pipelines.answer("How many orders?", "classic")
    assert out == {"pipeline": "classic", "tables": ["orders"], "sql": "SELECT 1", "result": {"rows": []},
                   "explanation": "x", "trace": None}


def test_a_broken_pipeline_comes_back_as_an_error(monkeypatch):
    def broken(*_, **__):
        raise FileNotFoundError("chess_index/values_other.pkl")
    monkeypatch.setattr(chess_pipeline, "answer_question", broken)
    out = pipelines.answer("How many orders?", "chess")
    assert out["sql"] is None and out["trace"] is None
    assert "FileNotFoundError" in out["result"]["error"] and "/build-schema-index" in out["result"]["error"]


def test_unknown_pipeline_is_refused():
    with pytest.raises(ValueError):
        pipelines.answer("How many orders?", "magic")
