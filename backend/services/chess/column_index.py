r"""Step 5 of the CHESS upgrade: one search entry per column.

CHESS's Information Retriever finds the columns a question needs by comparing
the question with each column's description ("context retrieval"). The old
index had one entry per table, so the app could only pick whole tables.

The descriptions come from the database itself: the COMMENT ON COLUMN text in
database/olist/schema.sql. Each entry also records whether the column is a
key and which column it links to, so later steps can always keep join keys.

Build (or rebuild) the index from the backend folder:
    .\venv\Scripts\python.exe -m services.chess.column_index
"""
from sqlalchemy import inspect

from database.db import engine, index_name

COLLECTION = index_name("columns")  # "columns" for olist (Step 13: one per database)


def _client():
    # Loaded on first use, so read_columns() works without the Chroma server.
    from services.schema_vector_service import schema_service
    return schema_service.client


def read_columns():
    """Every column with its type, description, and the keys it takes part in."""
    inspector = inspect(engine)
    columns = []
    for table in sorted(inspector.get_table_names()):
        primary = set(inspector.get_pk_constraint(table).get("constrained_columns") or [])
        links = {}
        for fk in inspector.get_foreign_keys(table):
            for column, target in zip(fk["constrained_columns"], fk["referred_columns"]):
                links[column] = f"{fk['referred_table']}.{target}"
        for col in inspector.get_columns(table):
            columns.append({
                "table": table,
                "column": col["name"],
                "type": str(col["type"]),
                "description": col.get("comment") or "",
                "primary_key": col["name"] in primary,
                "references": links.get(col["name"], ""),
            })
    return columns


def document(col):
    """The text that gets embedded for one column."""
    return f"{col['table']}.{col['column']} ({col['type']}): {col['description']}"


def build():
    """Replace the columns collection with one entry per column. Returns the count."""
    client = _client()
    try:
        client.delete_collection(COLLECTION)
    except Exception:
        pass  # first build: nothing to delete
    collection = client.create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})
    columns = read_columns()
    collection.add(
        ids=[f"{c['table']}.{c['column']}" for c in columns],
        documents=[document(c) for c in columns],
        metadatas=[{k: c[k] for k in ("table", "column", "type", "primary_key", "references")} for c in columns],
    )
    return len(columns)


def _query(texts, k):
    """One list of the k closest columns for each text."""
    # Fetched on every call, so a rebuild is picked up without a restart.
    collection = _client().get_collection(COLLECTION)
    found = collection.query(query_texts=list(texts), n_results=k)
    return [
        [{"id": i, **meta, "distance": round(dist, 4)} for i, meta, dist in zip(ids, metas, dists)]
        for ids, metas, dists in zip(found["ids"], found["metadatas"], found["distances"])
    ]


def search(text, k=10):
    """The k columns whose descriptions are closest in meaning to text."""
    return _query([text], k)[0]


def search_keywords(question, keywords, k=5, with_question=False):
    """CHESS context retrieval (Step 6): the k closest columns for each keyword, merged.

    A column found by several searches keeps its best (smallest) distance.
    The paper's code searches "question keyword" (with_question=True). Here
    each keyword is searched alone by default: with the small MiniLM model the
    question drowns out a one- or two-word keyword, so the paper's way found
    only 5.9 different columns per question and covered 30/40 dev questions,
    against 13.8 columns and 39/40 for keywords alone (results/retrieval_step6.json).
    No keywords means one search with the question.
    """
    queries = [f"{question} {kw}" if with_question else kw for kw in keywords] or [question]
    best = {}
    for hits in _query(queries, k):
        for hit in hits:
            if hit["id"] not in best or hit["distance"] < best[hit["id"]]["distance"]:
                best[hit["id"]] = hit
    return sorted(best.values(), key=lambda h: h["distance"])


if __name__ == "__main__":
    n = build()
    print(f"\nIndexed {n} columns into the '{COLLECTION}' collection.")
    example = "How many orders were placed by customers in Minas Gerais?"
    print(f"Example: {example}")
    for hit in search(example, k=5):
        print(f"  {hit['distance']:.3f}  {hit['id']}")
