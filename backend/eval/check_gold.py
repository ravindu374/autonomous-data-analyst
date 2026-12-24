r"""Run every gold SQL query in questions.yaml and write a report to check by eye.

Run it from the backend folder:
    .\venv\Scripts\python.exe -m eval.check_gold

Each query goes through run_query, the same read-only path the app uses.
The report (eval/reports/gold_report.md) shows each question, its SQL and
the first rows of its result. For each one, ask: is this the right answer
to the question? If yes, set checked: true for it in questions.yaml.
"""
import time
from collections import Counter
from pathlib import Path

import sqlglot
import yaml
from sqlglot import exp

from database.query_executor import run_query

HERE = Path(__file__).resolve().parent
QUESTIONS = HERE / "questions.yaml"
REPORT = HERE / "reports" / "gold_report.md"
CATEGORIES = ["simple", "join2", "join3", "date", "ranking", "value", "tricky"]
SHOW_ROWS = 10
SLOW_SECONDS = 2.0


def load_questions():
    questions = yaml.safe_load(QUESTIONS.read_text(encoding="utf-8-sig"))
    dupes = [i for i, n in Counter(q["id"] for q in questions).items() if n > 1]
    if dupes:
        raise SystemExit(f"Duplicate ids: {dupes}")
    for q in questions:
        missing = {"id", "category", "question", "sql", "checked"} - q.keys()
        if missing:
            raise SystemExit(f"{q.get('id')}: missing {sorted(missing)}")
        if q["category"] not in CATEGORIES:
            raise SystemExit(f"{q['id']}: unknown category '{q['category']}'")
    return questions


def tables_used(sql):
    """Names of the real tables a query reads. Subquery names are not tables."""
    tree = sqlglot.parse_one(sql, read="postgres")
    ctes = {c.alias_or_name for c in tree.find_all(exp.CTE)}
    return sorted({t.name for t in tree.find_all(exp.Table)} - ctes)


def cell(value):
    text = "NULL" if value is None else str(value)
    return text.replace("|", "\\|").replace("\n", " ")


def check(q):
    start = time.time()
    result = run_query(q["sql"])
    seconds = time.time() - start
    tables = tables_used(q["sql"])

    flags = []
    if "error" in result:
        flags.append("ERROR")
    else:
        if not result["rows"]:
            flags.append("EMPTY")
        if result["truncated"]:
            flags.append("TRUNCATED")
        if any(v is None for row in result["rows"] for v in row):
            flags.append("has NULL")
    if seconds > SLOW_SECONDS:
        flags.append("SLOW")
    if q["category"] == "join2" and len(tables) != 2:
        flags.append(f"join2 but {len(tables)} tables")
    if q["category"] == "join3" and len(tables) < 3:
        flags.append(f"join3 but {len(tables)} tables")
    return result, seconds, tables, flags


def section(q, result, tables):
    lines = [f"## {q['id']} ({q['category']})", "", f"**{q['question']}**", ""]
    if q.get("note"):
        lines += [f"Note: {q['note']}", ""]
    lines += ["```sql", q["sql"].strip(), "```", "", f"Tables: {', '.join(tables)}", ""]
    if "error" in result:
        return lines + [f"ERROR: {result['error']}", ""]
    rows = result["rows"]
    lines += ["| " + " | ".join(result["columns"]) + " |", "|" + "---|" * len(result["columns"])]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows[:SHOW_ROWS]]
    if len(rows) > SHOW_ROWS:
        lines += ["", f"... and {len(rows) - SHOW_ROWS} more rows ({len(rows)} in total)"]
    return lines + [""]


def main():
    questions = load_questions()
    counts = Counter(q["category"] for q in questions)
    print(f"{len(questions)} questions: " + ", ".join(f"{c} {counts[c]}" for c in CATEGORIES))

    summary, details, problems = [], [], 0
    for q in questions:
        result, seconds, tables, flags = check(q)
        problems += any(f != "has NULL" for f in flags)
        n_rows = len(result.get("rows", []))
        print(f"{q['id']:<5}{q['category']:<9}{n_rows:>5} rows {seconds:>6.2f}s  {', '.join(flags)}")
        summary.append(
            f"| {q['id']} | {q['category']} | {n_rows} | {seconds:.2f} | {', '.join(flags)} | {'yes' if q['checked'] else ''} |"
        )
        details += section(q, result, tables)

    checked = sum(bool(q["checked"]) for q in questions)
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(
        "\n".join(
            ["# Gold SQL report", "",
             f"{len(questions)} questions, {problems} with problems, {checked} checked.", "",
             "| id | category | rows | seconds | flags | checked |", "|---|---|---|---|---|---|",
             *summary, "", *details]
        ),
        encoding="utf-8",
    )
    print(f"\n{problems} with problems, {checked} of {len(questions)} checked.")
    print(f"Report: {REPORT}")


if __name__ == "__main__":
    main()
