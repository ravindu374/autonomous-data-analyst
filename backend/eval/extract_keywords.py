r"""Step 6: ask the small model for each dev question's keywords and save them.

Run it from the backend folder (Ollama must be running):
    .\venv\Scripts\python.exe -m eval.extract_keywords

It calls qwen2.5:3b once per question and writes results/keywords_dev.json:
the keywords, the raw answer and the seconds each call took. Later steps
read that file, so the keywords are fixed once and every comparison uses the
same ones. eval_retrieval --keywords then measures them without the model.
"""
import argparse
import json
import sys
import time

from eval.run_eval import RESULTS, load_questions
from services.chess import keywords as kw


def main():
    parser = argparse.ArgumentParser(description="Extract keywords for the eval questions with the small model.")
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    parser.add_argument("--final", action="store_true", help="required for --split test")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    if args.split == "test" and not args.final:
        sys.exit("The test split is for the final run only: add --final.")
    sys.stdout.reconfigure(encoding="utf-8")

    out = RESULTS / f"keywords_{args.split}.json"
    if out.exists() and not args.overwrite:
        sys.exit(f"{out.name} exists. Add --overwrite to replace it.")

    questions = load_questions(args.split, None)
    records = []
    kw.llm.invoke("Reply with {}")  # loads the model, so the first timing is fair
    for q in questions:
        start = time.time()
        words, raw = kw.extract_keywords(q["question"])
        seconds = round(time.time() - start, 2)
        records.append({"id": q["id"], "question": q["question"], "keywords": words, "raw": raw, "seconds": seconds})
        print(f"{q['id']}  {seconds:>5.2f}s  {words}")

    empty = [r["id"] for r in records if not r["keywords"]]
    summary = {
        "questions": len(records),
        "avg_keywords": round(sum(len(r["keywords"]) for r in records) / len(records), 1),
        "avg_seconds": round(sum(r["seconds"] for r in records) / len(records), 2),
        "empty": empty,
    }
    print(f"\n{summary['avg_keywords']} keywords and {summary['avg_seconds']} s per question; "
          f"no keywords for: {', '.join(empty) or 'none'}")
    RESULTS.mkdir(exist_ok=True)
    meta = {"model": kw.KEYWORD_MODEL, "temperature": 0, "seed": 0, "split": args.split}
    out.write_text(json.dumps({"meta": meta, "summary": summary, "questions": records},
                              indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
