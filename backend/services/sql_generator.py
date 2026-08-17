from services.ai_service import llm
import re

def extract_sql(text: str):

    # extract code inside ```sql ... ```
    match = re.search(r"```sql(.*?)```", text, re.DOTALL)

    if match:
        return match.group(1).strip()

    # fallback: remove explanations
    lines = text.strip().split("\n")

    sql_lines = []
    for line in lines:
        if line.lower().startswith("select"):
            sql_lines.append(line)
        elif sql_lines:
            sql_lines.append(line)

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

    if "from" not in sql.lower():
        # auto-fix
        table = tables[0] if tables else ""
        sql = sql.strip() + f" FROM {table}"

    return sql