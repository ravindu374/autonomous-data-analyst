"""Step 10: the SQL writer's fix loop, with a scripted model and a fake database."""
from services.chess.sql_writer import NO_ROWS, NO_SQL, clean_sql, problem_of, write_sql


class Script:
    """Plays back model answers in order and remembers the prompts."""

    def __init__(self, *sqls):
        self.sqls = list(sqls)
        self.prompts = []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        sql = self.sqls.pop(0)
        return ({"reasoning": "r", "sql": sql} if sql is not None else {"reasoning": "r"}), "raw"


def fake_run(sql):
    if "bad_column" in sql:
        return {"error": 'column "bad_column" does not exist\nLINE 1: ...'}
    if "nothing" in sql:
        return {"columns": ["n"], "rows": []}
    if "DELETE" in sql:
        return {"error": "BLOCKED: 'DELETE' is not allowed."}
    return {"columns": ["n"], "rows": [[1]]}


def test_a_working_query_is_not_revised():
    ask = Script("SELECT 1")
    sql, result, attempts = write_sql("q", "SCHEMA", ask=ask, run=fake_run)
    assert sql == "SELECT 1" and result["rows"] == [[1]] and len(attempts) == 1


def test_an_unknown_column_is_revised_with_the_wider_schema():
    ask = Script("SELECT bad_column FROM t", "SELECT good FROM t")
    sql, _, attempts = write_sql("q", "NARROW", wide_schema="WIDE", ask=ask, run=fake_run)
    assert sql == "SELECT good FROM t" and len(attempts) == 2
    assert attempts[0]["next_uses_wide_schema"] is True
    assert "WIDE" in ask.prompts[1] and 'column "bad_column" does not exist' in ask.prompts[1]
    assert "LINE 1" not in ask.prompts[1]  # only the first line of the error is sent


def test_no_rows_is_revised_with_the_same_schema():
    ask = Script("SELECT nothing", "SELECT 1")
    sql, _, attempts = write_sql("q", "NARROW", wide_schema="WIDE", ask=ask, run=fake_run)
    assert sql == "SELECT 1" and NO_ROWS in ask.prompts[1] and "NARROW" in ask.prompts[1]


def test_stops_after_three_revisions_and_keeps_the_best_attempt():
    ask = Script("SELECT nothing", "SELECT bad_column", "SELECT bad_column", "SELECT bad_column")
    sql, result, attempts = write_sql("q", "S", ask=ask, run=fake_run)
    assert len(attempts) == 4
    assert sql == "SELECT nothing" and result["rows"] == []  # no rows beats an error


def test_a_blocked_query_is_never_sent_back():
    ask = Script("DELETE FROM orders", "SELECT 1")
    sql, result, attempts = write_sql("q", "S", ask=ask, run=fake_run)
    assert len(attempts) == 1 and result["error"].startswith("BLOCKED")


def test_a_missing_query_is_asked_for_again():
    ask = Script(None, "SELECT 1")
    sql, _, attempts = write_sql("q", "S", ask=ask, run=fake_run)
    assert attempts[0]["problem"] == NO_SQL and sql == "SELECT 1"


def test_clean_sql_and_problem_of():
    assert clean_sql("```sql\nSELECT 1;\n```") == "SELECT 1"
    assert clean_sql(None) == ""
    assert problem_of({"rows": [[0]]}) is None  # a count of zero is an answer
    assert problem_of({"rows": []}) == NO_ROWS


def test_sampling_applies_to_the_first_query_only():
    calls = []

    def ask(prompt, **settings):
        calls.append(settings)
        return {"reasoning": "r", "sql": "SELECT nothing" if len(calls) == 1 else "SELECT 1"}, "raw"

    sql, _, _ = write_sql("q", "S", ask=ask, run=fake_run, sampling={"temperature": 0.5, "seed": 1})
    assert sql == "SELECT 1" and calls == [{"temperature": 0.5, "seed": 1}, {}]  # the revision uses temperature 0
