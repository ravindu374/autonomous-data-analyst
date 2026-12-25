r"""Step 8 check: do the value hints name the values the gold SQL filters on? No LLM is called.

Run it from the backend folder (after building the value index):
    .\venv\Scripts\python.exe -m eval.eval_values --keywords eval/results/keywords_dev.json

For each dev question, the keywords saved in Step 6 are matched to stored
values in three ways:
- "LSH top 1": the single most similar spelling per keyword (no filters);
- "LSH top 10": every candidate the index returns, up to 10 per search term;
- "CHESS filters": the paper's edit and meaning filters (services/chess/value_match.py).
A gold value is found when a hint names the same column and value as the
gold SQL's filter. A hint is on target when its column is one the gold SQL
uses; off-target hints can mislead the SQL writer.
"""
import argparse
import json
import sys
import time
from pathlib import Path

from eval.run_eval import RESULTS, load_questions
from eval.scoring import columns_used, value_conditions
from services.chess import value_index, value_match
from services.chess.column_index import read_columns
from services.chess.value_match import LSH_TOP_N, format_hint, match_values, search_terms


def lsh_hints(index, keywords, per_keyword_top1):
    hints = {}
    for keyword in keywords:
        hits = index.query(keyword, top_n=1) if per_keyword_top1 else [
            h for term in search_terms(keyword) for h in index.query(term, top_n=LSH_TOP_N)]
        for h in hits:
            hints[(h["table"], h["column"], h["value"])] = h
    return list(hints.values())


def main():
    parser = argparse.ArgumentParser(description="Measure value matching on the dev questions.")
    parser.add_argument("--keywords", required=True, help="keywords file from eval.extract_keywords")
    parser.add_argument("--name", default="values_step8")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    schema = {}
    for c in read_columns():
        schema.setdefault(c["table"], {})[c["column"]] = c["type"]
    keywords = {r["id"]: r["keywords"] for r in json.loads(Path(args.keywords).read_text(encoding="utf-8"))["questions"]}
    index = value_index.load()
    match_values(["warm up"], index=index)  # loads the embedding model before timing

    methods = ["LSH top 1", "LSH top 10", "CHESS filters"]
    rows = []
    for q in load_questions("dev", None):
        gold = {(col, val) for col, val in value_conditions(q["sql"], schema)}
        gold_columns = columns_used(q["sql"], schema)
        row = {"id": q["id"], "keywords": keywords[q["id"]], "gold_values": sorted(gold), "results": {}}
        for name in methods:
            if name == "CHESS filters":
                value_match._cache.clear()  # time each question cold, as if seen for the first time
            start = time.perf_counter()
            if name == "CHESS filters":
                hints = match_values(keywords[q["id"]], index=index)
            else:
                hints = lsh_hints(index, keywords[q["id"]], per_keyword_top1=(name == "LSH top 1"))
            seconds = time.perf_counter() - start
            pairs = {(f"{h['table']}.{h['column']}", h["value"]) for h in hints}
            row["results"][name] = {
                "hints": [format_hint(h) for h in hints],
                "found": sorted(gold & pairs),
                "on_target": sum(f"{h['table']}.{h['column']}" in gold_columns for h in hints),
                "ms": round(seconds * 1000, 1),
            }
        rows.append(row)

    with_gold = [r for r in rows if r["gold_values"]]
    n_gold = sum(len(r["gold_values"]) for r in with_gold)
    summary = {}
    for name in methods:
        res = [r["results"][name] for r in rows]
        total_hints = sum(len(x["hints"]) for x in res)
        summary[name] = {
            "gold_values_found": sum(len(r["results"][name]["found"]) for r in with_gold),
            "gold_values": n_gold,
            "avg_hints": round(total_hints / len(rows), 1),
            "on_target_share": round(sum(x["on_target"] for x in res) / total_hints, 3) if total_hints else 0,
            "avg_ms": round(sum(x["ms"] for x in res) / len(rows), 1),
        }

    print(f"{len(rows)} dev questions; {len(with_gold)} filter on {n_gold} text values\n")
    print(f"{'method':<16}{'gold found':>11}{'hints/question':>16}{'on target':>11}{'ms/question':>13}")
    for name, s in summary.items():
        print(f"{name:<16}{s['gold_values_found']:>6}/{s['gold_values']:<4}{s['avg_hints']:>16}"
              f"{s['on_target_share']:>11.0%}{s['avg_ms']:>13}")
    print("\nCHESS filters, questions that filter on a value:")
    for r in with_gold:
        res = r["results"]["CHESS filters"]
        mark = "found " if res["found"] else "missed"
        print(f"  {r['id']} {mark} gold {r['gold_values']}")
        print(f"         hints: {res['hints'][:6]}{' ...' if len(res['hints']) > 6 else ''}")

    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / f"{args.name}.json"
    out.write_text(json.dumps({"name": args.name, "keywords_file": args.keywords, "summary": summary,
                               "questions": rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
