r"""Step 13: the scale test table, built from finished runs (no model calls).

Run it from the backend folder after the three scale runs:
    .\venv\Scripts\python.exe -m eval.scale_table

Each pipeline's dev run on olist (11 tables, 70 columns) is compared with the
same pipeline on olist_scale (the same tables plus 26 decoy tables: 37 tables,
218 columns), question by question. Also compares the retrieval checks that
need no model: Baseline B's top-3 table search and CHESS's free filter.
The median time is given beside the mean because one scale question (q23 in
scale_chess) hit a stalled model call (116 tokens at 0.09 tokens per second
in Ollama's log, where about 10 is normal).

Writes eval/results/scale_step13.json and eval/reports/scale_step13.md.
"""
import json
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
REPORTS = HERE / "reports"
NOISE = 3  # as in Step 12: a difference of fewer questions is noise

# (label, run on olist, run on olist_scale)
PAIRS = [
    ("Baseline B (top-3 tables)", "baseline_b", "scale_b"),
    ("Baseline C (all tables)", "baseline_c", "scale_c"),
    ("CHESS", "chess_v2", "scale_chess"),
]


def load(name):
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


def side(run):
    qs, s = run["questions"], run["summary"]
    return {"run": run["name"], "database": run.get("database", "olist"), "correct": s["correct"],
            "avg_seconds": s["avg_seconds"], "median_seconds": round(statistics.median(q["seconds"] for q in qs), 1),
            "avg_llm_calls": s["avg_llm_calls"], "labels": s["labels"],
            "made_up_columns": s["labels"].get("made_up_column", 0)}


def main():
    rows = []
    for label, small_name, big_name in PAIRS:
        small, big = load(small_name), load(big_name)
        before = {q["id"]: q["correct"] for q in small["questions"]}
        after = {q["id"]: q["correct"] for q in big["questions"]}
        rows.append({
            "pipeline": label,
            "olist": side(small),
            "olist_scale": side(big) | {"num_ctx": big.get("num_ctx"), "decoys": big["summary"].get("decoys")},
            "change": sum(after.values()) - sum(before.values()),
            "noise": abs(sum(after.values()) - sum(before.values())) < NOISE,
            "gained": [i for i in before if after[i] and not before[i]],
            "lost": [i for i in before if before[i] and not after[i]],
        })

    top3_small, top3_big = load("retrieval_step6")["summary"]["top 3 tables"], load("scale_retrieval")["summary"]["top 3 tables"]
    free_small, free_big = load("schema_step9_free"), load("scale_schema_free")
    retrieval = {
        "baseline_top3_tables": {"olist": top3_small, "olist_scale": top3_big},
        "chess_free_filter": {
            name: run["summary"]["free_filter"] | {k: run["summary"][k] for k in ("avg_prompt_tokens", "max_prompt_tokens")}
            for name, run in (("olist", free_small), ("olist_scale", free_big))
        },
    }
    out = {"schemas": {"olist": "11 tables, 70 columns", "olist_scale": "37 tables, 218 columns (26 decoy tables)"},
           "rows": rows, "retrieval": retrieval}
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "scale_step13.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

    lines = ["# Step 13 scale test (dev split)", "",
             "olist: 11 tables, 70 columns. olist_scale: the same plus 26 decoy tables (Chinook music store, "
             f"Sakila DVD rental) = 37 tables, 218 columns. Changes under {NOISE} questions are noise.", "",
             "| Pipeline | olist | olist_scale | Change | Gained | Lost | Decoys shown / used | "
             "Median s (mean) olist -> scale | Made-up columns |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        a, b, d = r["olist"], r["olist_scale"], r["olist_scale"]["decoys"] or {}
        lines.append(
            f"| {r['pipeline']} | {a['correct']}/40 | {b['correct']}/40 | {r['change']:+d}{' (noise)' if r['noise'] else ''} | "
            f"{', '.join(r['gained']) or '-'} | {', '.join(r['lost']) or '-'} | "
            f"{d.get('avg_shown', '')} / {d.get('questions_using_one', '')} | "
            f"{a['median_seconds']} ({a['avg_seconds']}) -> {b['median_seconds']} ({b['avg_seconds']}) | "
            f"{a['made_up_columns']} -> {b['made_up_columns']} |")
    f = retrieval["chess_free_filter"]
    lines += ["",
              f"Baseline B top-3 tables cover {top3_small['covered']}/40 on olist and {top3_big['covered']}/40 on olist_scale.",
              f"CHESS free filter: covers {f['olist']['covered']}/40 -> {f['olist_scale']['covered']}/40, "
              f"{f['olist']['avg_columns']} -> {f['olist_scale']['avg_columns']} columns, precision "
              f"{f['olist']['precision']} -> {f['olist_scale']['precision']}, selector prompt about "
              f"{f['olist']['avg_prompt_tokens']} -> {f['olist_scale']['avg_prompt_tokens']} tokens."]
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "scale_step13.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nSaved {RESULTS / 'scale_step13.json'} and {REPORTS / 'scale_step13.md'}")


if __name__ == "__main__":
    main()
