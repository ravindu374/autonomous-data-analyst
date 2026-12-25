"""Step 14: which pipeline /ask-database runs, and what the UI is shown about it.

PIPELINE in backend/.env picks the default: "chess" (the default since the
final test run: 31/40 against 19/40, eval/results/test_*.json) or "classic".
A request may ask for either one, so the UI can put the two side by side.

Both pipelines return the same fields (tables, sql, result, explanation).
CHESS also returns a trace of its stages; ui_trace() keeps the parts a reader
can follow (keywords, matched values, chosen columns, SQL attempts, time per
stage) and drops what only the evaluation needs.
"""
import os

from services.chess import pipeline as chess_pipeline

PIPELINES = ("chess", "classic")
DEFAULT = os.getenv("PIPELINE", "chess").strip().lower()
if DEFAULT not in PIPELINES:
    raise RuntimeError(f"PIPELINE must be one of {PIPELINES}, not {DEFAULT!r}")


def ui_trace(trace):
    """The CHESS trace, cut down to what the answer panel shows."""
    graph = chess_pipeline.graph()
    kept = set(trace["selected"]["hints"])
    free = trace["free_filter"]
    return {
        "keywords": trace["keywords"],
        "values": [{"hint": h, "kept": h in kept} for h in trace["hints"]],
        "schema": {
            "total_tables": len(graph.columns),
            "total_columns": sum(len(cols) for cols in graph.columns.values()),
            "shortlist_tables": len(free["tables"]),
            "shortlist_columns": len(free["columns"]),
            "tables": trace["selected"]["tables"],
            "columns": trace["selected"]["columns"],
            "reasoning": trace["selected"]["reasoning"],
            "fallback": trace["selected"]["fallback"],
        },
        "attempts": [{"sql": a["sql"], "problem": a["problem"]} for a in trace["attempts"]],
        "seconds": trace["seconds"],
    }


def answer(question, pipeline=None):
    """Answer with the chosen pipeline (the default if None). Never raises for a
    pipeline failure: the error comes back in result, like a failed query."""
    name = pipeline or DEFAULT
    if name not in PIPELINES:
        raise ValueError(f"unknown pipeline {name!r}")
    try:
        if name == "classic":
            from services import classic_pipeline  # connects to Chroma when first loaded
            out = classic_pipeline.answer_question(question)
            return {"pipeline": name, **out, "trace": None}
        out = chess_pipeline.answer_question(question, explain=True)
        return {"pipeline": name, "tables": out["tables"], "sql": out["sql"], "result": out["result"],
                "explanation": out["explanation"], "trace": ui_trace(out["trace"])}
    except Exception as e:  # e.g. the CHESS indexes were never built for this database
        return {"pipeline": name, "tables": [], "sql": None, "explanation": None, "trace": None,
                "result": {"error": f"The {name} pipeline failed: {type(e).__name__}: {e}. "
                                    f"If the database changed, open /build-schema-index first."}}


def rebuild_indexes():
    """Rebuild every search index for the current database and forget cached copies.

    The classic table index (Chroma 'schema'), the CHESS column index (Chroma
    'columns') and the CHESS value index (chess_index/values.pkl); the names get
    the database's name for any database other than olist (database.db.index_name)."""
    from database.schema_extractor import _database_table_comments, extract_schema
    from services.chess import column_index, value_index
    from services.schema_vector_service import schema_service

    _database_table_comments.cache_clear()
    tables = extract_schema()
    schema_service.build_schema_index(tables)
    columns = column_index.build()
    stats, _ = value_index.build(save_stats=False)
    value_index._loaded = None   # the next question reads the new file
    chess_pipeline._graph = None  # and the new join map
    return {"tables": len(tables), "columns": columns, "values": stats["values"]}
