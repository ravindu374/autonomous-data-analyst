"""The CHESS pipeline, end to end (Steps 6 to 11).

1. keywords from the question (qwen2.5:3b, Step 6);
2. value hints for those keywords (value index + filters, Steps 7 and 8);
3. schema selection: free filter, one llama3 call, repair (Step 9);
4. SQL writing with up to 3 revisions (llama3, Step 10), once per candidate;
5. a vote on the candidates' results (Step 11).
answer_question() returns the same fields as the classic pipeline, plus a
trace of every stage for the evaluation and, later, the UI.
"""
import os
import time

from services.chess.column_index import read_columns
from services.chess.keywords import extract_keywords
from services.chess.llm import ask_json
from services.chess.schema_graph import SchemaGraph
from services.chess.schema_select import schema_text, select_schema
from services.chess.sql_writer import write_sql
from services.chess.value_match import format_hint, match_values
from services.chess.vote import vote

# 1: first dev run (chess_v1). 2: selector and writer told to use as few tables
# as possible; value hints shown as "Stored values like words in the question".
PROMPT_VERSION = 2

# Step 11: how many SQL candidates to write. Candidate 1 uses the model's
# settings (temperature 0); the others are sampled at SAMPLE_TEMPERATURE, the
# paper's setting for candidates (its CHESS_IR_CG_UT config), with seeds 1, 2, ...
# The paper's low-budget setup (CHESS_IR_SS_CG) writes a single candidate.
# Measured on the 40 dev questions (eval/results/chess_vote3.json), 3 candidates:
# voted 28, candidate 1 alone 29, any candidate right 32; all 3 agreed on 30
# questions; the vote fixed none and broke one (q06), at 32.1 s against 17.2 s
# per question. So the default stays at one candidate, as in the paper's
# low-budget setup.
CANDIDATES = int(os.getenv("CHESS_CANDIDATES", "1"))
SAMPLE_TEMPERATURE = 0.5

_graph = None


def graph():
    """The join map, read from the database once per process."""
    global _graph
    if _graph is None:
        _graph = SchemaGraph(read_columns())
    return _graph


def _candidate_summary(candidate, group):
    result = candidate["result"]
    return {
        "sql": candidate["sql"],
        "sampling": candidate["sampling"],
        "rows": None if "error" in result else len(result.get("rows") or []),
        "error": result["error"].strip().splitlines()[0] if result.get("error", "").strip() else None,
        "sql_attempts": len(candidate["attempts"]),
        "group": group,
    }


def answer_question(question, explain=False, widen_on_unknown=True, candidates=None):
    n_candidates = candidates or CANDIDATES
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
    written = []
    for k in range(n_candidates):
        sampling = None if k == 0 else {"temperature": SAMPLE_TEMPERATURE, "seed": k}
        sql, result, attempts = write_sql(question, chosen, wide, sampling=sampling)
        written.append({"sql": sql, "result": result, "attempts": attempts, "sampling": sampling})
    seconds["write"] = time.perf_counter() - start

    start = time.perf_counter()
    ballot = vote(written)
    seconds["vote"] = time.perf_counter() - start
    picked = written[ballot["winner"]]
    sql, result, attempts = picked["sql"], picked["result"], picked["attempts"]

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
        # the attempts of the candidate the vote picked
        "attempts": [{k: a[k] for k in ("sql", "problem", "reasoning") if k in a}
                     | {"wide_schema_next": a.get("next_uses_wide_schema", False)} for a in attempts],
        "candidates": [_candidate_summary(c, grp) for c, grp in zip(written, ballot["group_of"])],
        "vote": {"winner": ballot["winner"], "groups": ballot["groups"]},
        "seconds": {k: round(v, 2) for k, v in seconds.items()},
    }
    return {"tables": selection["tables"], "sql": sql, "result": result, "explanation": explanation,
            "trace": trace, "candidates": written}
