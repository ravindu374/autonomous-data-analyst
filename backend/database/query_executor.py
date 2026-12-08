from sqlalchemy import text
from database.db import engine, QUERY_TIMEOUT_MS, QUERY_MAX_ROWS
from services.sql_safety import check_read_only


def run_query(sql_query: str):
    rejection = check_read_only(sql_query)
    if rejection:
        return {"error": rejection}

    try:
        with engine.connect() as conn:
            # Set fresh for every query, so nothing an earlier query changed
            # in the session can switch these off.
            conn.execute(text("SET TRANSACTION READ ONLY"))
            conn.execute(text(f"SET LOCAL statement_timeout = {QUERY_TIMEOUT_MS}"))

            # stream_results uses a server-side cursor: only the rows we
            # fetch are sent to the backend, not the whole table.
            result = conn.execute(
                text(sql_query), execution_options={"stream_results": True}
            )
            columns = list(result.keys())
            rows = result.fetchmany(QUERY_MAX_ROWS + 1)
            result.close()

        truncated = len(rows) > QUERY_MAX_ROWS
        rows = rows[:QUERY_MAX_ROWS]

        return {
            "columns": columns,
            "rows": [list(row) for row in rows],
            "truncated": truncated,
            "max_rows": QUERY_MAX_ROWS,
        }

    except Exception as e:
        return {"error": str(e)}
