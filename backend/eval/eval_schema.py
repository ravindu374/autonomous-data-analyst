r"""Step 9 check: does the schema selector keep what the gold SQL needs, and drop the rest?

Run it from the backend folder:
    .\venv\Scripts\python.exe -m eval.eval_schema --keywords eval/results/keywords_dev.json            (one llama3 call per question)
    .\venv\Scripts\python.exe -m eval.eval_schema --keywords eval/results/keywords_dev.json --no-llm   (free filter only)

For each dev question, with the keywords saved in Step 6 and the value hints
of Step 8, it scores the free filter and, unless --no-llm, the llama3
selection after repair, against the columns the gold SQL uses (the measure
of the paper's Table 5):
- covered: every table the gold SQL uses is kept;
- recall: share of the gold SQL's columns kept ("all" = every one kept);
- precision: share of kept columns the gold SQL uses;
- gold values kept: the value hints for the gold SQL's filters that survive.
"""
import argparse
import json
import sys
import time
from pathlib import Path

from eval.run_eval import RESULTS, load_questions
from eval.scoring import columns_used, tables_used, value_conditions
from services.chess.column_index import read_columns
from services.chess.schema_graph import SchemaGraph
from services.chess.schema_select import build_prompt, free_filter, select_schema
from services.chess.value_match import format_hint, match_values


def score(tables, columns, gold, gold_tables):
    tables, columns = set(tables), set(columns)
    return {
        "covered": gold_tables <= tables,
        "recall": len(gold & columns) / len(gold) if gold else 1.0,
        "all_columns": gold <= columns,
        "precision": len(gold & columns) / len(columns) if columns else 0.0,
        "n_tables": len(tables), "n_columns": len(columns),
    }


def summarize(rows, stage):
    res = [r[stage] for r in rows]
    n = len(res)
    return {
        "covered": sum(x["covered"] for x in res),
        "all_columns": sum(x["all_columns"] for x in res),
        "recall": round(sum(x["recall"] for x in res) / n, 3),
        "precision": round(sum(x["precision"] for x in res) / n, 3),
        "avg_tables": round(sum(x["n_tables"] for x in res) / n, 1),
        "avg_columns": round(sum(x["n_columns"] for x in res) / n, 1),
        "gold_values_kept": sum(x["gold_values_kept"] for x in res),
    }


def main():
    parser = argparse.ArgumentParser(description="Measure the schema selector on the dev questions.")
    parser.add_argument("--keywords", required=True, help="keywords file from eval.extract_keywords")
    parser.add_argument("--no-llm", action="store_true", help="score the free filter only")
    parser.add_argument("--name", default=None)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    name = args.name or ("schema_step9_free" if args.no_llm else "schema_step9")
    out = RESULTS / f"{name}.json"
    if out.exists() and not args.overwrite:
        sys.exit(f"{out.name} exists. Add --overwrite to replace it.")

    graph = SchemaGraph(read_columns())
    keywords = {r["id"]: r["keywords"] for r in json.loads(Path(args.keywords).read_text(encoding="utf-8"))["questions"]}
    ask_json = None
    if not args.no_llm:
        from services.chess.llm import CHESS_MODEL, ask_json
        ask_json("Reply with {}")  # loads the model so the first timing is fair

    stages = ["free_filter"] if args.no_llm else ["free_filter", "selected"]
    rows = []
    for q in load_questions("dev", None):
        kws = keywords[q["id"]]
        gold = columns_used(q["sql"], graph.columns)
        gold_tables = set(tables_used(q["sql"]))
        gold_values = {f"{c} = '{v}'" for c, v in value_conditions(q["sql"], graph.columns)}
        hints = match_values(kws)
        row = {"id": q["id"], "category": q["category"], "gold_columns": sorted(gold)}
        if args.no_llm:
            tables, columns = free_filter(q["question"], kws, hints, graph)
            prompt = build_prompt(q["question"], tables, columns, graph, hints)
            row["prompt_chars"] = len(prompt)
            row["free_filter"] = score(tables, columns, gold, gold_tables)
            row["free_filter"]["gold_values_kept"] = sum(
                format_hint(h) in gold_values for h in hints if f"{h['table']}.{h['column']}" in columns)
            row["free_filter"]["columns"] = sorted(columns)
        else:
            start = time.perf_counter()
            sel = select_schema(q["question"], kws, hints, graph, ask_json)
            row["seconds"] = round(time.perf_counter() - start, 2)
            row["prompt_chars"] = sel["prompt_chars"]
            row["fallback"] = sel["fallback"]
            row["reasoning"], row["raw"] = sel["reasoning"], sel["raw"]
            ff = sel["free_filter"]
            row["free_filter"] = score(ff["tables"], ff["columns"], gold, gold_tables)
            row["free_filter"]["gold_values_kept"] = sum(
                format_hint(h) in gold_values for h in hints if f"{h['table']}.{h['column']}" in ff["columns"])
            row["free_filter"]["columns"] = ff["columns"]
            row["selected"] = score(sel["tables"], sel["columns"], gold, gold_tables)
            row["selected"]["gold_values_kept"] = sum(h in gold_values for h in sel["hints"])
            row["selected"]["columns"] = sel["columns"]
            row["selected"]["hints"] = sel["hints"]
            print(f"{q['id']} {row['seconds']:>5}s  covered {row['selected']['covered']!s:<5} "
                  f"recall {row['selected']['recall']:.2f}  {row['selected']['n_columns']} columns"
                  f"{'  (fallback)' if sel['fallback'] else ''}")
        row["gold_values"] = len(gold_values)
        rows.append(row)

    n = len(rows)
    summary = {stage: summarize(rows, stage) for stage in stages}
    summary["gold_values"] = sum(r["gold_values"] for r in rows)
    summary["avg_prompt_tokens"] = round(sum(r["prompt_chars"] for r in rows) / n / 4)  # about 4 characters a token
    summary["max_prompt_tokens"] = round(max(r["prompt_chars"] for r in rows) / 4)
    if not args.no_llm:
        summary["avg_seconds"] = round(sum(r["seconds"] for r in rows) / n, 2)
        summary["fallbacks"] = [r["id"] for r in rows if r["fallback"]]

    print(f"\n{n} dev questions\n")
    print(f"{'stage':<14}{'covered':>9}{'all cols':>10}{'recall':>8}{'precision':>11}{'tables':>8}{'columns':>9}{'values kept':>13}")
    for stage in stages:
        s = summary[stage]
        print(f"{stage:<14}{s['covered']:>6}/{n}{s['all_columns']:>7}/{n}{s['recall']:>8.2f}{s['precision']:>11.2f}"
              f"{s['avg_tables']:>8}{s['avg_columns']:>9}{s['gold_values_kept']:>9}/{summary['gold_values']}")
    print(f"\nPrompt about {summary['avg_prompt_tokens']} tokens on average, {summary['max_prompt_tokens']} at most")
    if not args.no_llm:
        print(f"{summary['avg_seconds']} s per question; fell back to the free filter for: "
              f"{', '.join(summary['fallbacks']) or 'none'}")
    for stage in stages:
        missed = [r["id"] for r in rows if not r[stage]["covered"]]
        print(f"{stage}: not covered: {', '.join(missed) or 'none'}")

    RESULTS.mkdir(exist_ok=True)
    meta = {"keywords_file": args.keywords, "llm": None if args.no_llm else CHESS_MODEL}
    out.write_text(json.dumps({"name": name, "meta": meta, "summary": summary, "questions": rows},
                              indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
