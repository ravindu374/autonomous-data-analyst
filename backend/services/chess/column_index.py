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

from database.db import engine
from services.schema_vector_service import schema_service

COLLECTION = "columns"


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
    client = schema_service.client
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


def search(text, k=10):
    """The k columns whose descriptions are closest in meaning to text."""
    # Fetched on every call, so a rebuild is picked up without a restart.
    collection = schema_service.client.get_collection(COLLECTION)
    found = collection.query(query_texts=[text], n_results=k)
    return [
        {"id": i, **meta, "distance": round(dist, 4)}
        for i, meta, dist in zip(found["ids"][0], found["metadatas"][0], found["distances"][0])
    ]


if __name__ == "__main__":
    n = build()
    print(f"\nIndexed {n} columns into the '{COLLECTION}' collection.")
    example = "How many orders were placed by customers in Minas Gerais?"
    print(f"Example: {example}")
    for hit in search(example, k=5):
        print(f"  {hit['distance']:.3f}  {hit['id']}")
