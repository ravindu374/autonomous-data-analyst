r"""Step 12: the ablation table, built from finished runs (no model calls).

Run it from the backend folder, after the ablate_* runs and eval.ablate_offline:
    .\venv\Scripts\python.exe -m eval.ablation_table

Each ablate_* run is compared with the full pipeline (chess_v2) question by
question. chess_vote3's first candidate is the same full pipeline run a second
time, so the questions where the two full runs disagree show the run-to-run
noise. The paper's column is Table 4 of CHESS (arXiv 2405.16755, v3): execution
accuracy on its 147-question dev subsample, full pipeline 64.62.

Writes eval/results/ablation_step12.json and eval/reports/ablation_step12.md.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
REPORTS = HERE / "reports"

FULL_RUN = "chess_v2"
SECOND_FULL_RUN = "chess_vote3"  # its first candidate is the full pipeline again
NOISE = 3  # a difference of fewer questions than this is treated as noise
PAPER_FULL = 64.62

# (ablation, what is switched off, the paper's Table 4 row, its accuracy)
ONLINE = [
    ("no_values", "value hints", "w/o retrieve_entity & context", 59.86),
    ("no_descriptions", "column descriptions", "w/o retrieve_entity & context", 59.86),
    ("no_filter", "keyword filter (selector sees all 70 columns)", "w/o filter_column", 61.90),
    ("no_selection", "llama3 selection call", "w/o select_tables / w/o select_columns", (58.50, 59.18)),
    ("no_schema_selection", "filter and selection (writer sees all 70 columns)",
     "Section 3.3: selection can hurt small schemas", None),
    ("no_wide", "wider schema in revisions (our addition)", None, None),
]
OFFLINE = [
    ("no_revise", "revisions (attempt 1 kept)", "w/o revise", 57.82),
    ("one_revise", "revisions after the first (1 revision)", "with 1-time revise", 61.22),
]


def load(name):
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


def paper_change(accuracy):
    if accuracy is None:
        return None
    if isinstance(accuracy, tuple):
        return [round(a - PAPER_FULL, 2) for a in accuracy]
    return round(accuracy - PAPER_FULL, 2)


def compare(full, ablated):
    """Both are {id: correct}; only the ablated run's ids are compared."""
    ids = list(ablated)
    base = sum(full[i] for i in ids)
    correct = sum(ablated.values())
    return {
        "questions": len(ids),
        "correct": correct,
        "full_on_same_questions": base,
        "change": correct - base,
        "noise": abs(correct - base) < NOISE,
        "gained": [i for i in ids if ablated[i] and not full[i]],
        "lost": [i for i in ids if full[i] and not ablated[i]],
    }


def main():
    full_run, second = load(FULL_RUN), load(SECOND_FULL_RUN)
    full = {q["id"]: q["correct"] for q in full_run["questions"]}
    again = {q["id"]: q["trace"]["candidates"][0]["correct"] for q in second["questions"]}

    rows = []
    for key, off, paper_row, paper_acc in ONLINE:
        run = load(f"ablate_{key}")
        row = {"ablation": key, "switched_off": off, "source": f"ablate_{key}",
               **compare(full, {q["id"]: q["correct"] for q in run["questions"]}),
               "avg_seconds": run["summary"]["avg_seconds"],
               "avg_llm_calls": run["summary"]["avg_llm_calls"],
               "paper_row": paper_row, "paper_change": paper_change(paper_acc)}
        if row["questions"] < len(full):
            row["note"] = "run only on the questions that used the wider schema in the full run"
        rows.append(row)

    offline = load("ablation_offline")
    for key, off, paper_row, paper_acc in OFFLINE:
        replay = {r["id"]: r[key] for r in offline["per_question"]}
        rows.append({"ablation": key, "switched_off": off, "source": "ablation_offline (replayed, no model calls)",
                     **compare(full, replay), "paper_row": paper_row, "paper_change": paper_change(paper_acc)})

    out = {
        "full_run": FULL_RUN,
        "full_correct": sum(full.values()),
        "questions": len(full),
        "full_avg_seconds": full_run["summary"]["avg_seconds"],
        "full_avg_llm_calls": full_run["summary"]["avg_llm_calls"],
        "second_full_run": f"{SECOND_FULL_RUN} candidate 1",
        "second_full_correct": sum(again.values()),
        "full_runs_disagree_on": [i for i in full if full[i] != again[i]],
        "noise_threshold_questions": NOISE,
        "paper_full": PAPER_FULL,
        "schema_reduction": offline["schema_reduction"],
        "avg_schema_chars": offline["avg_schema_chars"],
        "beats_full": [r["ablation"] for r in rows if r["change"] >= NOISE],
        "rows": rows,
    }
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "ablation_step12.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

    lines = [
        "# Step 12 ablation (dev split)", "",
        f"Full pipeline ({FULL_RUN}): {out['full_correct']}/{out['questions']}, "
        f"{out['full_avg_seconds']} s and {out['full_avg_llm_calls']} LLM calls per question. "
        f"Same pipeline again ({out['second_full_run']}): {out['second_full_correct']}/{out['questions']}; "
        f"the two runs disagree on {', '.join(out['full_runs_disagree_on']) or 'nothing'}.",
        f"Changes under {NOISE} questions are noise. Paper: Table 4, change in accuracy points from {PAPER_FULL}.", "",
        "| Switched off | Correct | Change | Noise? | Gained | Lost | s/q | Paper row | Paper change |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        pc = r["paper_change"]
        pc = " / ".join(map(str, pc)) if isinstance(pc, list) else ("" if pc is None else str(pc))
        lines.append(
            f"| {r['switched_off']} | {r['correct']}/{r['questions']} | {r['change']:+d} | "
            f"{'yes' if r['noise'] else 'no'} | {', '.join(r['gained']) or '-'} | {', '.join(r['lost']) or '-'} | "
            f"{r.get('avg_seconds', '')} | {r['paper_row'] or ''} | {pc} |")
    sr = out["schema_reduction"]
    lines += ["", f"Schema the writer reads: x{sr['all_columns_vs_selected']} smaller than all 70 columns "
                  f"(paper: about x5 fewer tokens).",
              f"Beats the full pipeline by {NOISE}+ questions: {', '.join(out['beats_full']) or 'none'}."]
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "ablation_step12.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nSaved {RESULTS / 'ablation_step12.json'} and {REPORTS / 'ablation_step12.md'}")


if __name__ == "__main__":
    main()
