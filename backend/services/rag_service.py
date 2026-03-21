from llama_index.core import VectorStoreIndex, Document, Settings
from llama_index.llms.ollama import Ollama
from llama_index.embeddings.ollama import OllamaEmbedding
import os

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")

Settings.llm = Ollama(
    model="llama3",
    base_url=OLLAMA_URL
)

Settings.embed_model = OllamaEmbedding(
    model_name="nomic-embed-text",
    base_url=OLLAMA_URL
)

class RAGService:
    def __init__(self):
        self.index = None
        print("RAGService instance created:", id(self))

    def build_index(self, analysis):
        print("Building index in instance:", id(self))

        text = str(analysis)
        documents = [Document(text=text)]

        self.index = VectorStoreIndex.from_documents(documents)

        print("Index created:", self.index is not None)

    def query(self, question):
        print("Querying in instance:", id(self))
        print("Index exists:", self.index is not None)

        if self.index is None:
            return "No dataset indexed yet"

        query_engine = self.index.as_query_engine()

        response = query_engine.query(question)

        return str(response)


# SINGLE SHARED INSTANCE
rag_service = RAGService()