from services.ai_service import llm

def explain_result(question, sql, result):

    # handle error case
    if "error" in result:
        return f"Query failed with error: {result['error']}"

    rows = result.get("rows", [])

    # prevent crash
    sample_rows = rows[:10] if rows else []

    truncated_note = ""
    if result.get("truncated"):
        truncated_note = (
            f"\nNote: the result was cut off at {result.get('max_rows')} rows. "
            "The real query returns more rows, so do not state the row count as a total.\n"
        )

    prompt = f"""
You are a data analyst.

A user asked:
{question}

The SQL query executed was:
{sql}

The result returned is:
Columns: {result.get("columns")}
Rows: {sample_rows}
{truncated_note}
Explain the result clearly.
"""

    response = llm.invoke(prompt)

    return response.strip()