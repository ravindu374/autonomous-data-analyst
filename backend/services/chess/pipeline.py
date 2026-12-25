"""The CHESS pipeline, end to end (Steps 6 to 10).

1. keywords from the question (qwen2.5:3b, Step 6);
2. value hints for those keywords (value index + filters, Steps 7 and 8);
3. schema selection: free filter, one llama3 call, repair (Step 9);
4. SQL writing with up to 3 revisions (llama3, Step 10).
answer_question() returns the same fields as the classic pipeline, plus a
trace of every stage for the evaluation and, later, the UI.
"""
import time

from services.chess.column_index import read_columns
from services.chess.keywords import extract_keywords
from services.chess.llm import ask_json
from services.chess.schema_graph import SchemaGraph
from services.chess.schema_select import schema_text, select_schema
from services.chess.sql_writer import write_sql
from services.chess.value_match import format_hint, match_values

# 1: first dev run (chess_v1). 2: selector and writer told to use as few tables
# as possible; value hints shown as "Stored values like words in the question".
PROMPT_VERSION = 2

_graph = None


def graph():
    """The join map, read from the database once per process."""
    global _graph
    if _graph is None:
        _graph = SchemaGraph(read_columns())
    return _graph


def answer_question(question, explain=False, widen_on_unknown=True):
    g = graph()
    seconds = {}

    start = time.perf_counter()
    keywords, _ = extract_keywords(question)
    seconds["keywords"] = time.perf_counter() - start

    start = time.perf_counter()
    hints = match_values(keywords)
    seconds["values"] = time.perf_counter() - start

    start = time.perf_counter()
    selection = select_schema(question, keywords, hints, g, ask_json)
    seconds["select"] = time.perf_counter() - start

    start = time.perf_counter()
    chosen = schema_text(set(selection["tables"]), set(selection["columns"]), g, hints)
    wide = None
    if widen_on_unknown:
        ff = selection["free_filter"]
        wide = schema_text(set(ff["tables"]), set(ff["columns"]), g, hints)
    sql, result, attempts = write_sql(question, chosen, wide)
    seconds["write"] = time.perf_counter() - start

    explanation = None
    if explain:
        from services.result_explainer import explain_result
        explanation = explain_result(question, sql, result)

    trace = {
        "keywords": keywords,
        "hints": [format_hint(h) for h in hints],
        "free_filter": selection["free_filter"],
        "selected": {"tables": selection["tables"], "columns": selection["columns"],
                     "hints": selection["hints"], "reasoning": selection["reasoning"],
                     "fallback": selection["fallback"]},
        "attempts": [{k: a[k] for k in ("sql", "problem", "reasoning") if k in a}
                     | {"wide_schema_next": a.get("next_uses_wide_schema", False)} for a in attempts],
        "seconds": {k: round(v, 2) for k, v in seconds.items()},
    }
    return {"tables": selection["tables"], "sql": sql, "result": result, "explanation": explanation, "trace": trace}
