r"""Does the search find what the gold SQL needs? No model is called.

Run it from the backend folder (after building the column index):
    .\venv\Scripts\python.exe -m eval.eval_retrieval --name retrieval_step5
    .\venv\Scripts\python.exe -m eval.eval_retrieval --name retrieval_step6 --keywords eval/results/keywords_dev.json

Ways of choosing what to show the model, compared on the dev questions:
- top 3 tables, with all their columns (Baselines A and B);
- top k columns for the whole question (Step 5);
- with --keywords: the top k columns for each keyword, merged (Step 6),
  searched as "question keyword" like the paper's code, or as the keyword alone.

A question is covered when every table its gold SQL uses was found. "+ joins"
also counts the tables on the shortest foreign-key path between the tables
found, which Step 9 will add. Column recall is the share of the gold SQL's
columns that were found; "non-key" leaves out join keys, which Step 9 always
adds back.
"""
import argparse
import contextlib
import io
import json
from collections import deque
from itertools import combinations
from pathlib import Path

with contextlib.redirect_stdout(io.StringIO()):  # these modules print while loading
    from eval.run_eval import RESULTS, load_questions
    from eval.scoring import columns_used, tables_used
    from services.chess.column_index import read_columns, search, search_keywords
    from services.schema_vector_service import schema_service


def share(found, wanted):
    return len(found & wanted) / len(wanted) if wanted else 1.0


def table_of(column_id):
    return column_id.split(".")[0]


class Schema:
    def __init__(self, columns):
        self.columns = {}  # table -> {column: type}
        self.keys = set()
        self.links = {}  # table -> tables it shares a foreign key with
        for c in columns:
            self.columns.setdefault(c["table"], {})[c["column"]] = c["type"]
            self.links.setdefault(c["table"], set())
            if c["primary_key"] or c["references"]:
                self.keys.add(f"{c['table']}.{c['column']}")
            if c["references"]:
                other = table_of(c["references"])
                self.links[c["table"]].add(other)
                self.links.setdefault(other, set()).add(c["table"])

    def path(self, start, end):
        """Tables on the shortest foreign-key path from start to end (empty if none)."""
        previous, todo = {start: None}, deque([start])
        while todo:
            table = todo.popleft()
            if table == end:
                break
            for other in self.links[table]:
                if other not in previous:
                    previous[other] = table
                    todo.append(other)
        if end not in previous:
            return set()
        tables, table = set(), end
        while table is not None:
            tables.add(table)
            table = previous[table]
        return tables

    def with_joins(self, tables):
        full = set(tables)
        for a, b in combinations(sorted(tables), 2):
            full |= self.path(a, b)
        return full


def measure(got, gold, gold_tables, schema):
    tables = {table_of(c) for c in got}
    return {
        "shown": len(got),
        "covered": gold_tables <= tables,
        "covered_joins": gold_tables <= schema.with_joins(tables),
        "recall": share(got, gold),
        "recall_non_key": share(got, gold - schema.keys),
    }


def main():
    parser = argparse.ArgumentParser(description="Measure table and column search on the dev questions.")
    parser.add_argument("--name", required=True)
    parser.add_argument("--keywords", help="keywords file from eval.extract_keywords")
    args = parser.parse_args()

    schema = Schema(read_columns())
    keywords = {}
    if args.keywords:
        keywords = {r["id"]: r["keywords"] for r in json.loads(Path(args.keywords).read_text(encoding="utf-8"))["questions"]}

    methods = {"top 3 tables": None, **{f"top {k} columns": k for k in (5, 10, 15, 20)}}
    if keywords:
        for k in (3, 5):
            methods[f"q+keyword, {k} each"] = ("question", k)
            methods[f"keyword, {k} each"] = ("alone", k)

    rows = []
    for q in load_questions("dev", None):
        gold = columns_used(q["sql"], schema.columns)
        gold_tables = set(tables_used(q["sql"]))
        with contextlib.redirect_stdout(io.StringIO()):
            top3 = schema_service.get_relevant_schema(q["question"])["tables"]
        hits = [h["id"] for h in search(q["question"], k=20)]
        row = {"id": q["id"], "category": q["category"], "gold_columns": sorted(gold),
               "keywords": keywords.get(q["id"]), "results": {}}
        for name, how in methods.items():
            if how is None:
                got = {f"{t}.{c}" for t in top3 for c in schema.columns[t]}
            elif isinstance(how, int):
                got = set(hits[:how])
            else:
                mode, k = how
                found = search_keywords(q["question"], keywords[q["id"]], k=k, with_question=(mode == "question"))
                got = {h["id"] for h in found}
            row["results"][name] = {**measure(got, gold, gold_tables, schema), "columns": sorted(got)}
        rows.append(row)

    n = len(rows)
    summary = {}
    for name in methods:
        res = [r["results"][name] for r in rows]
        summary[name] = {
            "avg_columns_shown": round(sum(x["shown"] for x in res) / n, 1),
            "covered": sum(x["covered"] for x in res),
            "covered_with_joins": sum(x["covered_joins"] for x in res),
            "recall": round(sum(x["recall"] for x in res) / n, 3),
            "recall_non_key": round(sum(x["recall_non_key"] for x in res) / n, 3),
            "not_covered_with_joins": [r["id"] for r, x in zip(rows, res) if not x["covered_joins"]],
        }

    print(f"{n} dev questions\n")
    print(f"{'what is shown':<22}{'columns':>8}{'covered':>9}{'+ joins':>9}{'recall':>8}{'non-key':>9}")
    for name, s in summary.items():
        print(f"{name:<22}{s['avg_columns_shown']:>8}{s['covered']:>6}/{n}{s['covered_with_joins']:>6}/{n}"
              f"{s['recall']:>8.2f}{s['recall_non_key']:>9.2f}")
    print("\nNot covered even with joins:")
    for name, s in summary.items():
        print(f"  {name:<22}{', '.join(s['not_covered_with_joins']) or 'none'}")

    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / f"{args.name}.json"
    meta = {"keywords_file": args.keywords}
    out.write_text(json.dumps({"name": args.name, "meta": meta, "summary": summary, "questions": rows},
                              indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
