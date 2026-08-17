from services.ai_service import llm
from services.sql_generator import extract_sql

def fix_sql(question, schema_text, sql, error):

    prompt = f"""
The SQL query below failed.

SQL:
{sql}

Error:
{error}

Schema:
{schema_text}

IMPORTANT:
- The error is due to incorrect column names or syntax
- You MUST fix the SQL
- Use ONLY exact column names from schema
- Do NOT repeat the same query
- Return ONLY SQL
- The fixed query MUST be a single read-only SELECT statement
- NEVER use INSERT, UPDATE, DELETE, DROP, TRUNCATE, ALTER, CREATE, GRANT, or REVOKE

Question:
{question}
"""

    response = llm.invoke(prompt)

    fixed_sql = extract_sql(response)

    print("Fixed SQL:", fixed_sql)

    return fixed_sql