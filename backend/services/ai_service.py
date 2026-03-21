from langchain_community.llms import Ollama
from langchain_ollama import OllamaLLM
import os

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
llm = OllamaLLM(
    model="llama3",
    base_url=OLLAMA_URL
)

def explain_dataset(analysis):

    prompt = f"""
    You are a data analyst.

    Dataset information:

    Rows: {analysis["rows"]}
    Columns: {analysis["columns"]}

    Column types:
    {analysis["column_types"]}

    Missing values:
    {analysis["missing_values"]}

    Summary statistics:
    {analysis["summary_statistics"]}

    Explain the dataset and suggest useful analyses.
    """

    response = llm.invoke(prompt)

    return response