from sqlalchemy import text
from database.db import engine

def run_query(sql_query: str):
    try:
        with engine.connect() as conn:
            result = conn.execute(text(sql_query))
            rows = result.fetchall()
            columns = result.keys()

        return {
            "columns": list(columns),
            "rows": [list(row) for row in rows]
        }

    except Exception as e:
        return {"error": str(e)}