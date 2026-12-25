r"""Score a pipeline on the test questions.

Run it from the backend folder:
    .\venv\Scripts\python.exe -m eval.run_eval --name baseline_a
    .\venv\Scripts\python.exe -m eval.run_eval --pipeline gold --name gold_check
    .\venv\Scripts\python.exe -m eval.run_eval --pipeline chess --candidates 3 --name chess_vote3

Scale test (Step 13): the same command with DB_NAME=olist_scale runs on the
Olist tables plus 26 decoy tables; the run then also counts how often the
model was shown or used a decoy table. Dev split only.

The second line is a self-test: it answers every question with its own gold
SQL, so it must score 100%. The third writes 3 SQL candidates per question
and votes (Step 11); every candidate is scored, so the run also shows how
candidate 1 alone would have done and how often any candidate was right.

Only the 40 dev questions run. The 40 test questions need --split test
--final and are run once, at the very end (Step 12).

Every run uses temperature 0 by default: the model always picks its most
likely next word, so running the same thing twice gives the same score.
If a service crashes (not the app's SQL failing), the question is tried
once more.

Writes eval/results/<name>.json (keep it: it is the evidence) and a
readable eval/reports/<name>.md.
"""
import argparse
import contextlib
import io
import json
import subprocess
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import yaml

from database.db import DB_NAME
from database.query_executor import run_query
from database.schema_extractor import TABLE_DESCRIPTIONS
from eval.scoring import error_label, rows_match, tables_used
from services import ai_service, classic_pipeline, intent_analyzer, result_explainer, sql_fixer, sql_generator
from services.chess import keywords as chess_keywords
from services.chess import llm as chess_llm
from services.chess import pipeline as chess_pipeline

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
REPORTS = HERE / "reports"
CATEGORIES = ["simple", "join2", "join3", "date", "ranking", "value", "tricky"]
APP_TABLES = set(TABLE_DESCRIPTIONS)  # the 11 Olist tables; anything else in olist_scale is a decoy
SCALE = DB_NAME != "olist"


class CountingLLM:
    """Stands in for an llm object: counts each call, then passes it on.

    Several stand-ins can share one count (calls), so the classic models and
    the CHESS models are all counted per question.
    """

    def __init__(self, llm, shared=None):
        self.llm = llm
        self.shared = shared or self
        self.calls = 0

    def invoke(self, *args, **kwargs):
        self.shared.calls += 1
        return self.llm.invoke(*args, **kwargs)


def setup_llm(temperature):
    ai_service.llm.temperature = temperature
    ai_service.llm.seed = 0
    counter = CountingLLM(ai_service.llm)
    for module in (ai_service, intent_analyzer, sql_generator, sql_fixer, result_explainer):
        module.llm = counter
    # CHESS: llama3 for selection and SQL (temperature as asked), qwen2.5:3b for keywords (always 0)
    chess_llm.llm.temperature = temperature
    chess_llm.llm.seed = 0
    chess_llm.llm = CountingLLM(chess_llm.llm, shared=counter)
    chess_keywords.llm = CountingLLM(chess_keywords.llm, shared=counter)
    return counter


# A pipeline takes one question (a dict from questions.yaml) and returns the
# final SQL, the tables it was shown, and the result of running the SQL.
def classic(q):
    out = classic_pipeline.answer_question(q["question"], explain=False)
    return {"sql": out["sql"], "tables": out["tables"], "result": out["result"]}


def classic_all(q):
    """Baseline C: the classic pipeline, but every table is sent to the model."""
    out = classic_pipeline.answer_question(q["question"], explain=False, n_tables=None)
    return {"sql": out["sql"], "tables": out["tables"], "result": out["result"]}


def gold(q):
    return {"sql": q["sql"], "tables": tables_used(q["sql"]), "result": run_query(q["sql"])}


def chess(q):
    """CHESS-lite (Steps 6 to 11): keywords, value hints, schema selection, SQL candidates, vote."""
    out = chess_pipeline.answer_question(q["question"], explain=False)
    return {"sql": out["sql"], "tables": out["tables"], "result": out["result"], "trace": out["trace"],
            "candidates": out["candidates"]}


def vote_pattern(candidates):
    """How the candidates agreed, e.g. "3", "2+1", "1+1+1", "2, 1 failed"."""
    sizes = Counter(c["group"] for c in candidates if c["group"] is not None)
    failed = sum(c["group"] is None for c in candidates)
    text = "+".join(str(n) for n in sorted(sizes.values(), reverse=True)) or "0"
    return text + (f", {failed} failed" if failed else "")


PIPELINES = {"classic": classic, "classic_all": classic_all, "gold": gold, "chess": chess}


def load_questions(split, ids):
    questions = yaml.safe_load((HERE / "questions.yaml").read_text(encoding="utf-8-sig"))
    chosen = set(json.loads((HERE / "split.json").read_text(encoding="utf-8"))[split])
    if ids:
        unknown = set(ids) - chosen
        if unknown:
            raise SystemExit(f"Not in the {split} split: {', '.join(sorted(unknown))}")
        chosen = set(ids)
    return [q for q in questions if q["id"] in chosen]


def score_one(q, pipeline, counter):
    gold_result = run_query(q["sql"])
    if "error" in gold_result:
        raise SystemExit(f"{q['id']}: the gold SQL failed: {gold_result['error']}")

    # The app reports its own failures (bad SQL, blocked SQL) in the result, so
    # an exception here means a service broke, e.g. the model server crashed.
    # That says nothing about the app, so the question gets one more try.
    log = io.StringIO()
    for attempt in (1, 2):
        calls_before, start = counter.calls, time.time()
        try:
            with contextlib.redirect_stdout(log):
                out = pipeline(q)
            crash = None
            break
        except Exception as e:  # keep going: one broken question should not stop the run
            out, crash = {"sql": None, "tables": [], "result": {"error": str(e)}}, f"{type(e).__name__}: {e}"
            log.write(f"\n[attempt {attempt} crashed: {crash}]\n")
            if attempt == 1:
                time.sleep(5)
    seconds = time.time() - start

    result = out["result"]
    error = result.get("error")
    pred_rows = [] if error else result["rows"]
    correct = error is None and rows_match(gold_result["rows"], pred_rows)
    relaxed = error is None and rows_match(gold_result["rows"], pred_rows, allow_extra_columns=True)
    gold_tables = tables_used(q["sql"]) or []

    if correct:
        label = "correct"
    elif crash:
        label = "crash"
    else:
        label = error_label(error, q["sql"], out["sql"], out["tables"])

    record = {
        "id": q["id"],
        "category": q["category"],
        "question": q["question"],
        "gold_sql": q["sql"].strip(),
        "sql": out["sql"],
        "correct": correct,
        "correct_relaxed": relaxed,
        "label": label,
        "error": crash or error,
        "rows": len(pred_rows),
        "gold_rows": len(gold_result["rows"]),
        "tables_shown": out["tables"],
        "gold_tables": gold_tables,
        "all_gold_tables_shown": set(gold_tables) <= set(out["tables"] or []),
        "seconds": round(seconds, 2),
        "llm_calls": counter.calls - calls_before,
        "attempts": attempt,
    }
    if SCALE:
        record["decoys_shown"] = sorted(set(out["tables"] or []) - APP_TABLES)
        record["decoys_used"] = sorted(set(tables_used(out["sql"] or "") or []) - APP_TABLES)
    if out.get("trace"):
        record["trace"] = out["trace"]
        # score every SQL candidate, not only the one the vote picked
        for summary, candidate in zip(out["trace"].get("candidates", []), out.get("candidates", [])):
            r = candidate["result"]
            summary["correct"] = "error" not in r and rows_match(gold_result["rows"], r["rows"])
    return record, log.getvalue()


def summarize(records):
    n = len(records)
    by_category = defaultdict(lambda: {"n": 0, "correct": 0, "correct_relaxed": 0})
    for r in records:
        c = by_category[r["category"]]
        c["n"] += 1
        c["correct"] += r["correct"]
        c["correct_relaxed"] += r["correct_relaxed"]
    traced = [r["trace"] for r in records if r.get("trace")]
    extra = {}
    if traced:
        stages = sorted({k for t in traced for k in t["seconds"]})
        extra["chess"] = {
            "avg_sql_attempts": round(sum(len(t["attempts"]) for t in traced) / len(traced), 2),
            "revised": sum(len(t["attempts"]) > 1 for t in traced),
            "wide_schema_used": sum(any(a["wide_schema_next"] for a in t["attempts"]) for t in traced),
            "selector_fallbacks": sum(t["selected"]["fallback"] for t in traced),
            "avg_stage_seconds": {s: round(sum(t["seconds"].get(s, 0) for t in traced) / len(traced), 2) for s in stages},
        }
        voted = [r for r in records if len(r.get("trace", {}).get("candidates", [])) > 1]
        if voted:
            first_ok = [r["trace"]["candidates"][0]["correct"] for r in voted]
            extra["chess"]["vote"] = {
                "candidates": len(voted[0]["trace"]["candidates"]),
                "avg_sql_attempts_all_candidates": round(
                    sum(c["sql_attempts"] for r in voted for c in r["trace"]["candidates"]) / len(voted), 2),
                "first_candidate_correct": sum(first_ok),
                "voted_correct": sum(r["correct"] for r in voted),
                "any_candidate_correct": sum(any(c["correct"] for c in r["trace"]["candidates"]) for r in voted),
                "fixed_by_vote": [r["id"] for r, ok in zip(voted, first_ok) if r["correct"] and not ok],
                "broken_by_vote": [r["id"] for r, ok in zip(voted, first_ok) if ok and not r["correct"]],
                "patterns": dict(Counter(vote_pattern(r["trace"]["candidates"]) for r in voted).most_common()),
            }
    if SCALE:
        extra["decoys"] = {
            "avg_shown": round(sum(len(r["decoys_shown"]) for r in records) / n, 2),
            "questions_shown_any": sum(bool(r["decoys_shown"]) for r in records),
            "questions_using_one": sum(bool(r["decoys_used"]) for r in records),
            "used_in": [r["id"] for r in records if r["decoys_used"]],
        }
    return extra | {
        "questions": n,
        "correct": sum(r["correct"] for r in records),
        "correct_relaxed": sum(r["correct_relaxed"] for r in records),
        "accuracy": round(100 * sum(r["correct"] for r in records) / n, 1),
        "accuracy_relaxed": round(100 * sum(r["correct_relaxed"] for r in records) / n, 1),
        "all_gold_tables_shown": sum(r["all_gold_tables_shown"] for r in records),
        "avg_seconds": round(sum(r["seconds"] for r in records) / n, 1),
        "avg_llm_calls": round(sum(r["llm_calls"] for r in records) / n, 2),
        "labels": dict(Counter(r["label"] for r in records).most_common()),
        "by_category": {c: by_category[c] for c in CATEGORIES if c in by_category},
    }


def report_markdown(meta, summary, records):
    s = summary
    lines = [
        f"# {meta['name']}", "",
        f"Pipeline `{meta['pipeline']}`, {meta['split']} split, temperature {meta['temperature']}, "
        f"commit {meta['commit']}, {meta['started']}."
        + (f" Ablation `{meta['ablate']}`: {meta['ablate_meaning']}." if meta.get("ablate") else ""), "",
        f"- **Execution accuracy:** {s['correct']}/{s['questions']} = {s['accuracy']}%",
        f"- **Relaxed (extra columns allowed):** {s['correct_relaxed']}/{s['questions']} = {s['accuracy_relaxed']}%",
        f"- **All needed tables shown to the model:** {s['all_gold_tables_shown']}/{s['questions']}",
        f"- **Average:** {s['avg_seconds']} s and {s['avg_llm_calls']} LLM calls per question",
    ]
    d = s.get("decoys")
    if d:
        lines.append(f"- **Decoy tables ({meta['database']}):** {d['avg_shown']} shown per question, "
                     f"used by {d['questions_using_one']} answers ({', '.join(d['used_in']) or 'none'})")
    v = s.get("chess", {}).get("vote")
    if v:
        lines += [
            f"- **Vote over {v['candidates']} SQL candidates:** voted {v['voted_correct']}, candidate 1 alone "
            f"{v['first_candidate_correct']}, any candidate right {v['any_candidate_correct']}; "
            f"fixed by the vote: {', '.join(v['fixed_by_vote']) or 'none'}; "
            f"broken by the vote: {', '.join(v['broken_by_vote']) or 'none'}",
        ]
    lines += ["", "| category | questions | correct | relaxed |", "|---|---|---|---|"]
    lines += [f"| {c} | {v['n']} | {v['correct']} | {v['correct_relaxed']} |" for c, v in s["by_category"].items()]
    lines += ["", "| label | count |", "|---|---|"] + [f"| {k} | {v} |" for k, v in s["labels"].items()]
    lines += ["", "## Wrong answers", ""]
    for r in records:
        if r["correct"]:
            continue
        lines += [
            f"### {r['id']} ({r['category']}): {r['label']}", "", f"**{r['question']}**", "",
            f"Tables shown: {', '.join(r['tables_shown'] or [])}. Needed: {', '.join(r['gold_tables'])}.", "",
            "App SQL:", "```sql", (r["sql"] or "").strip(), "```", "",
            "Gold SQL:", "```sql", r["gold_sql"], "```", "",
        ]
        if r["error"]:
            lines += [f"Error: `{r['error'].splitlines()[0]}`", ""]
        else:
            lines += [f"Returned {r['rows']} rows; gold has {r['gold_rows']}.", ""]
        if r.get("decoys_used"):
            lines += [f"Decoy tables used: {', '.join(r['decoys_used'])}.", ""]
        t = r.get("trace")
        if t:
            lines += [
                f"- Keywords: {', '.join(t['keywords'])}",
                f"- Value hints kept: {'; '.join(t['selected']['hints']) or 'none'}",
                f"- Columns chosen: {', '.join(t['selected']['columns'])}",
            ]
            lines += [f"- Attempt {i}: {a['problem'] or 'ran with rows'}"
                      f"{' (next revision saw the wider schema)' if a['wide_schema_next'] else ''}"
                      for i, a in enumerate(t["attempts"], 1)]
            if len(t.get("candidates", [])) > 1:
                lines.append(f"- Candidates (vote {vote_pattern(t['candidates'])}, picked {t['vote']['winner'] + 1}): " + "; ".join(
                    f"{i}: {'right' if c['correct'] else 'wrong'}, "
                    + ("error" if c["group"] is None else f"group {c['group'] + 1}, {c['rows']} rows")
                    for i, c in enumerate(t["candidates"], 1)))
            lines.append("")
    return "\n".join(lines)


def git_commit():
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=HERE, check=True
        ).stdout.strip()
    except Exception:
        return "unknown"


def main():
    parser = argparse.ArgumentParser(description="Score a pipeline on the test questions.")
    parser.add_argument("--name", required=True, help="name of this run, e.g. baseline_a")
    parser.add_argument("--pipeline", default="classic", choices=sorted(PIPELINES))
    parser.add_argument("--split", default="dev", choices=["dev", "test"])
    parser.add_argument("--final", action="store_true", help="needed to run the test split")
    parser.add_argument("--ids", help="only these questions, e.g. q03,q05")
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--candidates", type=int, default=1, help="chess only: SQL candidates per question (Step 11)")
    parser.add_argument("--ablate", choices=sorted(chess_pipeline.ABLATIONS),
                        help="chess only, dev only: switch off one part (Step 12)")
    parser.add_argument("--num-ctx", type=int, help="the model's context window in tokens (Ollama's default here is 4096)")
    parser.add_argument("--overwrite", action="store_true", help="replace an existing result with this name")
    args = parser.parse_args()

    if args.split == "test" and not args.final:
        raise SystemExit("The test split runs once, at the end. Add --final if this is that run.")
    if args.split == "test" and SCALE:
        raise SystemExit(f"Runs on {DB_NAME} use the dev split; the test split was run once, in Step 12.")
    out_json = RESULTS / f"{args.name}.json"
    if out_json.exists() and not args.overwrite:
        raise SystemExit(f"{out_json.name} already exists. Use another --name, or --overwrite.")

    questions = load_questions(args.split, args.ids.split(",") if args.ids else None)
    counter = setup_llm(args.temperature)
    pipeline = PIPELINES[args.pipeline]
    meta = {
        "name": args.name,
        "pipeline": args.pipeline,
        "split": args.split,
        "temperature": args.temperature,
        "model": ai_service.llm.llm.model,
        "commit": git_commit(),
        "started": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "database": DB_NAME,
    }
    if args.num_ctx:
        # Ollama cuts a prompt longer than the window without saying so; a bigger
        # window keeps every table in. Set on the classic model and on llama3 for CHESS.
        for model in (ai_service.llm, chess_llm.llm):
            getattr(model, "llm", model).num_ctx = args.num_ctx
        meta["num_ctx"] = args.num_ctx
    if args.pipeline == "chess":
        meta["chess_prompt_version"] = chess_pipeline.PROMPT_VERSION
        keyword_llm = getattr(chess_keywords.llm, "llm", chess_keywords.llm)  # under the call counter
        meta["keyword_model_on"] = "cpu" if keyword_llm.num_gpu == 0 else "gpu"
        chess_pipeline.CANDIDATES = args.candidates
        meta["chess_candidates"] = args.candidates
        if args.candidates > 1:
            meta["sample_temperature"] = chess_pipeline.SAMPLE_TEMPERATURE
        if args.ablate:
            if args.split == "test":
                raise SystemExit("Ablations run on the dev split only; the test split is for the final pipeline.")
            chess_pipeline.ABLATE = args.ablate
            meta["ablate"] = args.ablate
            meta["ablate_meaning"] = chess_pipeline.ABLATIONS[args.ablate]
            if args.ablate in chess_pipeline.SHOWS_WHOLE_SCHEMA:
                # All 70 columns come to about 3,100-3,400 tokens; Ollama's default window
                # on this GPU is 4,096 and it cuts longer prompts silently. 8,192 is
                # llama3's own limit, so nothing is cut.
                getattr(chess_llm.llm, "llm", chess_llm.llm).num_ctx = 8192
                meta["num_ctx"] = 8192
    elif args.candidates != 1 or args.ablate:
        raise SystemExit("--candidates and --ablate are for the chess pipeline.")
    print(f"{args.name}: {len(questions)} {args.split} questions, pipeline {args.pipeline}, "
          f"model {meta['model']}, temperature {args.temperature}"
          + (f", database {DB_NAME}" if SCALE else "") + (f", context {args.num_ctx} tokens" if args.num_ctx else "")
          + (f", {args.candidates} candidates" if args.candidates > 1 else "")
          + (f"\nAblation {args.ablate}: {chess_pipeline.ABLATIONS[args.ablate]}" if args.ablate else "") + "\n")

    records, logs = [], []
    for i, q in enumerate(questions, 1):
        record, log = score_one(q, pipeline, counter)
        records.append(record)
        logs.append(f"===== {q['id']}: {q['question']}\n{log}")
        verdict = "OK  " if record["correct"] else "FAIL"
        cands = record.get("trace", {}).get("candidates", [])
        vote_note = ""
        if len(cands) > 1:
            vote_note = (f"vote {vote_pattern(cands)}, right: "
                         + ("".join(str(j) for j, c in enumerate(cands, 1) if c["correct"]) or "none") + "  ")
        print(f"[{i:>2}/{len(questions)}] {q['id']} {q['category']:<8} {verdict} "
              f"{record['seconds']:>5.1f}s {record['llm_calls']} calls  {vote_note}"
              f"{'' if record['correct'] else record['label']}")

    summary = summarize(records)
    RESULTS.mkdir(exist_ok=True)
    REPORTS.mkdir(exist_ok=True)
    out_json.write_text(json.dumps({**meta, "summary": summary, "questions": records}, indent=2, default=str),
                        encoding="utf-8")
    (REPORTS / f"{args.name}.md").write_text(report_markdown(meta, summary, records), encoding="utf-8")
    (REPORTS / f"{args.name}.log").write_text("\n".join(logs), encoding="utf-8")

    s = summary
    print(f"\nExecution accuracy: {s['correct']}/{s['questions']} = {s['accuracy']}%   "
          f"relaxed: {s['correct_relaxed']}/{s['questions']} = {s['accuracy_relaxed']}%")
    print(f"All needed tables shown: {s['all_gold_tables_shown']}/{s['questions']}   "
          f"average {s['avg_seconds']} s, {s['avg_llm_calls']} LLM calls")
    print("By category: " + ", ".join(f"{c} {v['correct']}/{v['n']}" for c, v in s["by_category"].items()))
    print("Labels: " + ", ".join(f"{k} {v}" for k, v in s["labels"].items()))
    if "decoys" in s:
        d = s["decoys"]
        print(f"Decoy tables: {d['avg_shown']} shown per question (on {d['questions_shown_any']} questions), "
              f"used by {d['questions_using_one']} answers: {', '.join(d['used_in']) or 'none'}")
    if "chess" in s:
        c = s["chess"]
        print(f"CHESS: {c['avg_sql_attempts']} SQL attempts per question, {c['revised']} revised, "
              f"wide schema used {c['wide_schema_used']}, selector fallbacks {c['selector_fallbacks']}")
        print("Seconds per stage: " + ", ".join(f"{k} {v}" for k, v in c["avg_stage_seconds"].items()))
        if "vote" in c:
            v = c["vote"]
            print(f"Vote over {v['candidates']} candidates: voted {v['voted_correct']}, candidate 1 alone "
                  f"{v['first_candidate_correct']}, any candidate right {v['any_candidate_correct']} (of {s['questions']})")
            print(f"Fixed by the vote: {', '.join(v['fixed_by_vote']) or 'none'}   "
                  f"broken by the vote: {', '.join(v['broken_by_vote']) or 'none'}")
            print("Agreement: " + ", ".join(f"{k} x{n}" for k, n in v["patterns"].items())
                  + f"   SQL attempts per question, all candidates: {v['avg_sql_attempts_all_candidates']}")
    print(f"\nSaved {out_json} and {REPORTS / (args.name + '.md')}")


if __name__ == "__main__":
    main()
