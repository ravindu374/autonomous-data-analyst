"""The llama3 calls the CHESS pipeline makes, all answered in JSON.

Ollama's JSON mode makes the model return one JSON object, so there is no
free text to cut SQL out of (the cause of bug B2 in the classic pipeline).
Temperature 0 and a fixed seed keep runs repeatable.
"""
import json
import os
import re

from langchain_ollama import OllamaLLM

CHESS_MODEL = os.getenv("CHESS_MODEL", "llama3")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")

llm = OllamaLLM(model=CHESS_MODEL, base_url=OLLAMA_URL, temperature=0, seed=0, format="json", num_predict=700)


def parse_json(text):
    """The JSON object in the model's answer, or None."""
    text = (text or "").strip()
    try:
        found = json.loads(text)
    except ValueError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return None
        try:
            found = json.loads(match.group(0))
        except ValueError:
            return None
    return found if isinstance(found, dict) else None


def ask_json(prompt):
    """Send the prompt; return (parsed object or None, raw answer)."""
    raw = llm.invoke(prompt)
    return parse_json(raw), raw
