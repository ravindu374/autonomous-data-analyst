from services.ai_service import llm
import re

def extract_sql(text: str):

    # 1. A fenced code block, ```sql ... ``` or just ``` ... ```
    match = re.search(r"```(?:sql)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if match and match.group(1).strip():
        return match.group(1).strip()

    # 2. No complete fence: take the lines from the first SELECT or WITH and stop
    #    at a closing fence or at the end of the statement (;). Before, everything
    #    after the SQL was kept, so an explanation became part of the query and
    #    the safety check blocked it (bug B2).
    sql_lines = []
    for line in text.strip().split("\n"):
        stripped = line.strip()
        if not sql_lines and not re.match(r"(select|with)\b", stripped, re.IGNORECASE):
            continue
        if stripped.startswith("```"):
            break
        sql_lines.append(line)
        if stripped.endswith(";"):
            break

    return "\n".join(sql_lines).strip()


def generate_sql(question, schema_text, intent):

    prompt = f"""
    You are an expert SQL generator.

    Schema:
    {schema_text}

    STRICT RULES:
    - Use ONLY column names exactly as shown in schema
    - DO NOT invent column names
    - DO NOT simplify names (e.g., do NOT use 'price' if actual column is 'priceeach')
    - Pay close attention to column spelling
    - Use correct table aliases
    - ALWAYS include FROM and JOIN conditions
    - Output ONLY SQL (no explanation, no markdown)
    - Generate ONLY a single read-only SELECT statement
    - NEVER generate INSERT, UPDATE, DELETE, DROP, TRUNCATE, ALTER, CREATE, GRANT, REVOKE,
      or any other statement that modifies data or schema, even if the question asks you to
      clear, delete, remove, update, or otherwise change data

    Question:
    {question}
    """

    response = llm.invoke(prompt)

    sql = extract_sql(response)

    print("Generated SQL:", sql)

    return sql

def validate_sql(sql, tables):

    # An empty answer stays empty, so the safety check reports it. Before, it
    # became " FROM payments", a broken query (bug B8).
    if sql.strip() and "from" not in sql.lower():
        # auto-fix
        table = tables[0] if tables else ""
        sql = sql.strip() + f" FROM {table}"

    return sql