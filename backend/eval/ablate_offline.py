r"""Step 12 ablations that need no model calls, from a finished CHESS run.

Run it from the backend folder:
    .\venv\Scripts\python.exe -m eval.ablate_offline

1. Revisions (the paper's "w/o revise" and "with 1-time revise" rows). Each
   query in a run's trace was written before any later revision existed, so
   stopping the fix loop early is the same as cutting the trace: with no
   revision the answer is attempt 1; with one revision it is the better of
   attempts 1 and 2 (rows over no rows over an error, the later of equals,
   as in sql_writer). The kept queries are run again and scored.
2. Schema size (the paper's "x5 fewer tokens" claim for schema selection):
   the characters of the schema the writer saw, for the selected schema,
   the free filter's schema and all 70 columns.

Writes eval/results/ablation_offline.json.
"""
import argparse
import json
from pathlib import Path

import yaml

from database.query_executor import run_query
from eval.scoring import rows_match
from services.chess.column_index import read_columns
from services.chess.schema_graph import SchemaGraph
from services.chess.schema_select import all_columns, schema_text
from services.chess.sql_writer import NO_ROWS

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"


def rank(attempt):
    """2 = rows, 1 = no rows, 0 = error or no SQL (as sql_writer._rank)."""
    if attempt["problem"] is None:
        return 2
    return 1 if attempt["problem"] == NO_ROWS else 0


def kept(attempts):
    return max(reversed(attempts), key=rank)


def score(sql, gold_rows):
    if not sql:
        return False
    result = run_query(sql)
    return "error" not in result and rows_match(gold_rows, result["rows"])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default="chess_v2", help="the CHESS run to replay")
    args = parser.parse_args()

    run = json.loads((RESULTS / f"{args.source}.json").read_text(encoding="utf-8"))
    gold_sql = {q["id"]: q["sql"] for q in yaml.safe_load((HERE / "questions.yaml").read_text(encoding="utf-8-sig"))}
    graph = SchemaGraph(read_columns())
    every_table, every_column = all_columns(graph)
    whole = len(schema_text(every_table, every_column, graph, []))

    rows, sizes = [], []
    for q in run["questions"]:
        attempts = q["trace"]["attempts"]
        gold_rows = run_query(gold_sql[q["id"]])["rows"]
        rows.append({
            "id": q["id"],
            "full": q["correct"],
            "full_replayed": score(kept(attempts)["sql"], gold_rows),
            "no_revise": score(attempts[0]["sql"], gold_rows),
            "one_revise": score(kept(attempts[:2])["sql"], gold_rows),
            "attempts": len(attempts),
        })
        sel, ff = q["trace"]["selected"], q["trace"]["free_filter"]
        sizes.append({
            "id": q["id"],
            "selected": len(schema_text(set(sel["tables"]), set(sel["columns"]), graph, [])),
            "free_filter": len(schema_text(set(ff["tables"]), set(ff["columns"]), graph, [])),
            "all_columns": whole,
        })

    n = len(rows)
    total = {k: sum(r[k] for r in rows) for k in ("full", "full_replayed", "no_revise", "one_revise")}
    avg = {k: round(sum(s[k] for s in sizes) / n) for k in ("selected", "free_filter", "all_columns")}
    out = {
        "source": args.source,
        "questions": n,
        "correct": total,
        "revision_fixed": [r["id"] for r in rows if r["full_replayed"] and not r["no_revise"]],
        "revision_broke": [r["id"] for r in rows if r["no_revise"] and not r["full_replayed"]],
        "replay_differs": [r["id"] for r in rows if r["full"] != r["full_replayed"]],
        "avg_schema_chars": avg,
        "schema_reduction": {"all_columns_vs_selected": round(avg["all_columns"] / avg["selected"], 1),
                             "free_filter_vs_selected": round(avg["free_filter"] / avg["selected"], 1)},
        "per_question": rows,
        "schema_sizes": sizes,
    }
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "ablation_offline.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

    print(f"Replaying {args.source}: {n} questions")
    print(f"  full (as recorded) {total['full']}, full (replayed) {total['full_replayed']}")
    print(f"  w/o revise {total['no_revise']}, with 1-time revise {total['one_revise']}")
    print(f"  revisions fixed: {', '.join(out['revision_fixed']) or 'none'};"
          f" broke: {', '.join(out['revision_broke']) or 'none'}")
    if out["replay_differs"]:
        print(f"  replay differs from the record on: {', '.join(out['replay_differs'])}")
    print(f"Schema the writer saw, average characters: selected {avg['selected']}, free filter "
          f"{avg['free_filter']}, all columns {avg['all_columns']} "
          f"(x{out['schema_reduction']['all_columns_vs_selected']} smaller than all columns)")
    print(f"Saved {RESULTS / 'ablation_offline.json'}")


if __name__ == "__main__":
    main()
