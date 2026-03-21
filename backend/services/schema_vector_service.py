import chromadb

class SchemaVectorService:

    def __init__(self):
        print("Schema Vector Service Initialized")

        self.client = chromadb.PersistentClient(path="./schema_db")

        # safe load or create
        try:
            self.collection = self.client.get_collection("schema")
            print("Loaded existing collection")
        except:
            self.collection = self.client.create_collection("schema")
            print("Created new collection")

    def build_schema_index(self, schema_data):

        print("Rebuilding schema collection...")

        # delete safely
        try:
            self.client.delete_collection("schema")
        except:
            print("Collection not found, creating new one")

        self.collection = self.client.create_collection("schema")

        for i, item in enumerate(schema_data):
            print("Adding:", item["text"])

            self.collection.add(
                documents=[item["text"]],
                ids=[str(i)]
            )

        print("Schema stored in Chroma")

    def get_relevant_schema(self, question):

        print("Question:", question)

        results = self.collection.query(
            query_texts=[question],
            n_results=3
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