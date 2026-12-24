"""Step 6: reading the small model's keyword answer, and merging keyword searches."""
import pytest

from services.chess.keywords import PROMPT, parse_keywords


def test_reads_the_json_object_it_asks_for():
    assert parse_keywords('{"keywords": ["payments", "credit card", "São Paulo"]}') == [
        "payments", "credit card", "São Paulo",
    ]


def test_reads_a_bare_list_and_a_fenced_python_list():
    assert parse_keywords('["orders", "late"]') == ["orders", "late"]
    assert parse_keywords("```python\n['orders', \"customer's state\"]\n```") == ["orders", "customer's state"]


def test_finds_a_list_inside_extra_text():
    assert parse_keywords('Here you go: ["sellers", "states"] Hope this helps.') == ["sellers", "states"]


def test_drops_blanks_repeats_and_non_text_items():
    assert parse_keywords('{"keywords": ["Orders", " orders ", "", 2018, null, ["x"]]}') == ["Orders", "2018"]


def test_unreadable_answers_give_no_keywords():
    for text in ("", "no keywords", '{"words": ["x"]}', '{"keywords": "orders"}', "[unclosed"):
        assert parse_keywords(text) == []


def test_prompt_has_one_place_for_the_question():
    assert PROMPT.count("<<QUESTION>>") == 1


def test_keyword_searches_merge_by_best_distance(monkeypatch):
    try:
        from services.chess import column_index
    except Exception as exc:  # the module connects to Chroma when it loads
        pytest.skip(f"Chroma not reachable: {exc}")
    seen = []

    def fake_query(texts, k):
        seen.extend(texts)
        return [
            [{"id": "customers.customer_state", "distance": 0.5}, {"id": "orders.order_id", "distance": 0.7}],
            [{"id": "customers.customer_state", "distance": 0.3}, {"id": "sellers.seller_state", "distance": 0.4}],
        ]

    monkeypatch.setattr(column_index, "_query", fake_query)
    hits = column_index.search_keywords("Which states?", ["customers", "states"], k=2)
    assert seen == ["customers", "states"]
    assert [(h["id"], h["distance"]) for h in hits] == [
        ("customers.customer_state", 0.3), ("sellers.seller_state", 0.4), ("orders.order_id", 0.7),
    ]
    column_index.search_keywords("Which states?", ["states"], k=2, with_question=True)
    assert seen[-1] == "Which states? states"
