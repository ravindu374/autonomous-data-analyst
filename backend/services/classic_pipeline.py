"""Today's question-answering pipeline, kept as one function.

The /ask-database route and the evaluation script (Step 3) both call
answer_question(), so the test set measures exactly what the app does.
The steps are the same as the old route body; the logic did not change.
"""

from database.query_executor import run_query
from services.intent_analyzer import analyze_intent
from services.result_explainer import explain_result
from services.schema_vector_service import schema_service
from services.sql_fixer import fix_sql
from services.sql_generator import generate_sql, validate_sql
from services.sql_safety import REJECTION_PREFIX


def answer_question(question, explain=True, n_tables=3):
    """Answer one question with the classic pipeline.

    explain=False skips the plain-English summary (about 8 s with llama3);
    the evaluation only needs the SQL and its result.
    """

    # 1. Intent (passed on, but not really used yet: bug B4)
    intent = analyze_intent(question)

    # 2. The n_tables table descriptions closest to the question (None = all tables)
    schema = schema_service.get_relevant_schema(question, n_results=n_tables)
    schema_text = "\n".join(schema["schema_text"])

    # 3. llama3 writes the SQL
    sql = generate_sql(question, schema_text, intent)
    sql = validate_sql(sql, schema["tables"])

    # 4. Run it (the guard inside run_query blocks anything that is not a SELECT)
    result = run_query(sql)
    print("SQL RESULT:", result)

    # 5. One repair attempt, but never for a deliberately blocked query
    if "error" in result and not result["error"].startswith(REJECTION_PREFIX):
        print("SQL failed, attempting fix...")
        sql = fix_sql(question, schema_text, sql, result["error"])
        result = run_query(sql)

    # 6. Plain-English summary
    explanation = explain_result(question, sql, result) if explain else None

    return {
        "tables": schema["tables"],
        "sql": sql,
        "result": result,
        "explanation": explanation,
    }
