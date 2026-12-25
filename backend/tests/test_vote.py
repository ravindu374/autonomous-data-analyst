"""Step 11: choosing among SQL candidates by their results."""
from datetime import date
from decimal import Decimal

from services.chess.vote import result_key, vote


def rows(*r):
    return {"columns": ["a"] * len(r[0]) if r else [], "rows": [list(x) for x in r]}


ERROR = {"error": "boom"}


def test_the_biggest_group_wins():
    cands = [{"sql": "A", "result": rows([1])}, {"sql": "B", "result": rows([2])}, {"sql": "C", "result": rows([2])}]
    out = vote(cands)
    assert out["winner"] == 1 and out["groups"] == [[0], [1, 2]] and out["group_of"] == [0, 1, 1]


def test_a_three_way_split_keeps_candidate_one():
    cands = [{"sql": "A", "result": rows([1])}, {"sql": "B", "result": rows([2])}, {"sql": "C", "result": rows([3])}]
    assert vote(cands)["winner"] == 0


def test_a_failed_query_gets_no_vote():
    cands = [{"sql": "A", "result": ERROR}, {"sql": "B", "result": rows([2])}, {"sql": "C", "result": ERROR}]
    out = vote(cands)
    assert out["winner"] == 1 and out["group_of"] == [None, 0, None]


def test_all_failed_returns_candidate_one():
    cands = [{"sql": "A", "result": ERROR}, {"sql": "B", "result": ERROR}]
    assert vote(cands) == {"winner": 0, "groups": [], "group_of": [None, None]}


def test_rows_beat_no_rows_even_with_fewer_votes():
    empty = {"columns": ["a"], "rows": []}
    cands = [{"sql": "A", "result": empty}, {"sql": "B", "result": empty}, {"sql": "C", "result": rows([5])}]
    assert vote(cands)["winner"] == 2


def test_the_shortest_sql_in_the_winning_group_is_returned():
    cands = [{"sql": "SELECT long_one", "result": rows([1])}, {"sql": "SELECT x", "result": rows([1])}]
    assert vote(cands)["winner"] == 1


def test_same_answer_written_two_ways_agrees():
    # row order, column order and number formatting do not matter
    a = rows(["SP", Decimal("10.004")], ["RJ", Decimal("3")])
    b = rows([3.0, "RJ"], [10.0, "SP"])
    assert result_key(a) == result_key(b)


def test_different_answers_do_not_agree():
    assert result_key(rows(["SP", 10])) != result_key(rows(["SP", 11]))
    assert result_key(rows(["SP", 10])) != result_key(rows(["SP", 10, 1]))  # an extra column
    assert result_key(rows([date(2018, 1, 1)])) == result_key(rows([date(2018, 1, 1)]))


def test_no_rows_and_errors_have_their_own_keys():
    assert result_key({"columns": ["a"], "rows": []}) == frozenset()
    assert result_key(ERROR) is None
