"""Step 10 of the CHESS upgrade: the SQL writer and its fix loop.

The paper's Candidate Generator writes a query, runs it, and sends it back
for revision when it fails or returns nothing. Here:

- llama3 answers in JSON, {"reasoning": ..., "sql": ...}, so the SQL never
  has to be cut out of free text (the cause of bugs B2 and B8);
- a query is revised when it errors, returns no rows, or is missing, up to
  3 times; a query the safety check blocked is never sent back, so the model
  cannot work its way around the check;
- when the error names a column or table that does not exist, the revision
  is shown the wider schema of the free filter (Step 9), in case the
  selector dropped what the query needs (an addition to the paper);
- the answer kept is the best attempt: rows over no rows over an error, the
  latest among equals (the paper keeps the last).

Step 11 calls write_sql once per candidate. A sampled candidate's first
query uses its own temperature and seed; its revisions use the model's
settings (temperature 0), as the paper's revise step does.
"""
import re

from database.query_executor import run_query
from services.chess.llm import ask_json
from services.sql_safety import REJECTION_PREFIX

MAX_REVISIONS = 3

RULES = """Rules:
- Write one PostgreSQL SELECT statement. Never change data. Keep it as simple as the question allows.
- Use only the tables the question needs, even if more are listed: a table is needed only if the query
  reads a column from it or must pass through it to join two needed tables. An extra join can drop rows
  (inner join) or repeat them (one-to-many), which changes counts and sums.
- Join tables only with the join conditions shown.
- "Stored values like words in the question" are real values from the database. If you filter on that
  column, use the exact stored spelling. Use them only when that column is what the question means.
- Follow each column's description: it says what the column holds and how to use it.
- Return only the columns the question asks for, as plain rows and columns."""

WRITE_PROMPT = """You are an expert PostgreSQL analyst. Write one SQL query that answers the question.

Database:
<<SCHEMA>>

<<RULES>>

Question: <<QUESTION>>

Answer with JSON only, reasoning first:
{"reasoning": "<how the query answers the question, in two or three sentences>", "sql": "<the query>"}"""

REVISE_PROMPT = """You are an expert PostgreSQL analyst. The query below was written to answer the question, but it has a problem.

Database:
<<SCHEMA>>

<<RULES>>

Question: <<QUESTION>>

Query:
<<SQL>>

Problem: <<PROBLEM>>

Find the cause and write a corrected query.
Answer with JSON only, reasoning first:
{"reasoning": "<what was wrong and how you fixed it>", "sql": "<the corrected query>"}"""

NO_ROWS = ("It ran without an error but returned no rows. Check the filter values (use the exact stored values "
           "listed), the join conditions and any date conditions.")
NO_SQL = "No SQL query was given."
UNKNOWN_NAME = re.compile(r"(column|relation) .* does not exist", re.IGNORECASE)


def clean_sql(sql):
    """The query without code fences or a trailing semicolon."""
    if not isinstance(sql, str):
        return ""
    sql = re.sub(r"```(?:sql)?", "", sql, flags=re.IGNORECASE).strip()
    return sql.rstrip(";").strip()


def problem_of(result):
    """Why a result needs a revision, or None if it is fine."""
    if "error" in result:
        return result["error"].strip().splitlines()[0] if result["error"].strip() else "The query failed."
    if not result.get("rows"):
        return NO_ROWS
    return None


def _rank(attempt):
    result = attempt["result"]
    return 0 if "error" in result else (1 if not result.get("rows") else 2)


def write_sql(question, schema, wide_schema=None, ask=ask_json, run=run_query, max_revisions=MAX_REVISIONS,
              sampling=None):
    """Write, run and revise. Returns (sql, result, attempts).

    sampling, e.g. {"temperature": 0.5, "seed": 1}, applies to the first query only.
    """
    prompt = WRITE_PROMPT.replace("<<SCHEMA>>", schema).replace("<<RULES>>", RULES).replace("<<QUESTION>>", question)
    attempts = []
    for revision in range(max_revisions + 1):
        answer, raw = ask(prompt, **sampling) if sampling and revision == 0 else ask(prompt)
        sql = clean_sql((answer or {}).get("sql"))
        result = run(sql) if sql else {"error": NO_SQL}
        problem = None if sql else NO_SQL
        problem = problem or problem_of(result)
        blocked = "error" in result and result["error"].startswith(REJECTION_PREFIX)
        attempts.append({"sql": sql, "result": result, "problem": problem,
                         "reasoning": (answer or {}).get("reasoning", ""), "raw": raw})
        if problem is None or blocked or revision == max_revisions:
            break
        widened = bool(wide_schema and UNKNOWN_NAME.search(problem))
        attempts[-1]["next_uses_wide_schema"] = widened
        prompt = (REVISE_PROMPT.replace("<<SCHEMA>>", wide_schema if widened else schema)
                  .replace("<<RULES>>", RULES).replace("<<QUESTION>>", question)
                  .replace("<<SQL>>", sql or "(none)").replace("<<PROBLEM>>", problem))
    best = max(reversed(attempts), key=_rank)  # the latest among equals
    return best["sql"], best["result"], attempts
