from sqlalchemy import text
from database.db import engine
from services.sql_safety import check_read_only

def run_query(sql_query: str):
    rejection = check_read_only(sql_query)
    if rejection:
        return {"error": rejection}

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