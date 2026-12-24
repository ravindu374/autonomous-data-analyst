r"""Step 5 check: does the search find what the gold SQL needs? No model is called.

Run it from the backend folder (after building the column index):
    .\venv\Scripts\python.exe -m eval.eval_retrieval --name retrieval_step5

For each dev question it compares two ways of choosing what to show the model:
- old: the 3 closest tables, with all their columns (Baselines A and B);
- new: the k closest columns (k = 5, 10, 15, 20).
A question is covered when every table its gold SQL uses was found. Column
recall is the share of the gold SQL's columns that were found. Recall without
join keys is shown too, because Step 9 always adds the keys back.
"""
import argparse
import contextlib
import io
import json

with contextlib.redirect_stdout(io.StringIO()):  # these modules print while loading
    from eval.run_eval import RESULTS, load_questions
    from eval.scoring import columns_used, tables_used
    from services.chess.column_index import read_columns, search
    from services.schema_vector_service import schema_service

KS = (5, 10, 15, 20)


def share(found, wanted):
    return len(found & wanted) / len(wanted) if wanted else 1.0


def main():
    parser = argparse.ArgumentParser(description="Measure table and column search on the dev questions.")
    parser.add_argument("--name", default="retrieval_step5")
    args = parser.parse_args()

    columns = read_columns()
    schema, keys, width = {}, set(), {}
    for c in columns:
        schema.setdefault(c["table"], {})[c["column"]] = c["type"]
        width[c["table"]] = width.get(c["table"], 0) + 1
        if c["primary_key"] or c["references"]:
            keys.add(f"{c['table']}.{c['column']}")

    rows = []
    for q in load_questions("dev", None):
        gold = columns_used(q["sql"], schema)
        gold_tables = set(tables_used(q["sql"]))
        with contextlib.redirect_stdout(io.StringIO()):
            top3 = schema_service.get_relevant_schema(q["question"])["tables"]
        hits = [h["id"] for h in search(q["question"], k=max(KS))]
        old_found = {g for g in gold if g.split(".")[0] in top3}
        row = {
            "id": q["id"], "category": q["category"], "gold_columns": sorted(gold), "top3_tables": top3,
            "old": {"covered": gold_tables <= set(top3), "recall": share(old_found, gold),
                    "recall_non_key": share(old_found, gold - keys), "shown": sum(width[t] for t in top3)},
            "hits": hits,
        }
        for k in KS:
            got = set(hits[:k])
            row[f"k{k}"] = {"covered": gold_tables <= {h.split(".")[0] for h in got},
                            "recall": share(got, gold), "recall_non_key": share(got, gold - keys), "shown": k}
        rows.append(row)

    n = len(rows)
    summary = {}
    for name in ["old"] + [f"k{k}" for k in KS]:
        summary[name] = {
            "covered": sum(r[name]["covered"] for r in rows),
            "recall": round(sum(r[name]["recall"] for r in rows) / n, 3),
            "recall_non_key": round(sum(r[name]["recall_non_key"] for r in rows) / n, 3),
            "avg_columns_shown": round(sum(r[name]["shown"] for r in rows) / n, 1),
        }

    print(f"{n} dev questions\n")
    print(f"{'what is shown':<26}{'columns':>8}{'covered':>9}{'recall':>8}{'non-key':>9}")
    for name, s in summary.items():
        label = "old: top 3 tables" if name == "old" else f"new: top {name[1:]} columns"
        print(f"{label:<26}{s['avg_columns_shown']:>8}{s['covered']:>6}/{n}{s['recall']:>8.2f}{s['recall_non_key']:>9.2f}")
    missed = [r["id"] for r in rows if not r["k20"]["covered"]]
    print(f"\nNot covered even with 20 columns: {', '.join(missed) or 'none'}")

    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / f"{args.name}.json"
    out.write_text(json.dumps({"name": args.name, "summary": summary, "questions": rows}, indent=2), encoding="utf-8")
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
