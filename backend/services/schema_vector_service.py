import os
from pathlib import Path

import chromadb
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from database.db import index_name  # noqa: E402  (needs the .env values above)

COLLECTION = index_name("schema")  # "schema" for olist; other databases get their own (Step 13)


def _make_client():
    # CHROMA_HOST set: talk to a Chroma server (e.g. the Docker container).
    # Not set: use the on-disk store in ./schema_db as before.
    host = os.getenv("CHROMA_HOST")
    if host:
        port = int(os.getenv("CHROMA_PORT", "8000"))
        print(f"Using Chroma server at {host}:{port}")
        return chromadb.HttpClient(host=host, port=port)

    print("Using local Chroma store at ./schema_db")
    return chromadb.PersistentClient(path="./schema_db")


class SchemaVectorService:

    def __init__(self):
        print("Schema Vector Service Initialized")

        self.client = _make_client()

        # safe load or create
        try:
            self.collection = self.client.get_collection(COLLECTION)
            print("Loaded existing collection")
        except:
            self.collection = self.client.create_collection(COLLECTION)
            print("Created new collection")

    def build_schema_index(self, schema_data):

        print("Rebuilding schema collection...")

        # delete safely
        try:
            self.client.delete_collection(COLLECTION)
        except:
            print("Collection not found, creating new one")

        self.collection = self.client.create_collection(COLLECTION)

        for i, item in enumerate(schema_data):
            print("Adding:", item["text"])

            self.collection.add(
                documents=[item["text"]],
                ids=[str(i)]
            )

        print("Schema stored in Chroma")

    def get_relevant_schema(self, question, n_results=3):
        """The n_results tables closest to the question. None means all tables."""

        print("Question:", question)

        results = self.collection.query(
            query_texts=[question],
            n_results=n_results or self.collection.count()
        )

        documents = results.get("documents", [[]])[0]

        tables = []
        full_texts = []

        for doc in documents:
            print("Doc:", doc)
            full_texts.append(doc)

            # extract table name
            if "table named" in doc.lower():
                table_name = doc.split("'")[1]
                tables.append(table_name)

        return {
            "tables": tables,
            "schema_text": full_texts
        }


schema_service = SchemaVectorService()