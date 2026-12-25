"""The llama3 calls the CHESS pipeline makes, all answered in JSON.

Ollama's JSON mode makes the model return one JSON object, so there is no
free text to cut SQL out of (the cause of bug B2 in the classic pipeline).
Temperature 0 and a fixed seed keep runs repeatable. A single call can ask
for another temperature and seed (Step 11 samples extra SQL candidates)
without changing the shared model object.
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


# The sampling settings langchain-ollama sends to Ollama (OllamaLLM._generate_params).
# A call that passes its own options replaces all of them, so all are copied.
OPTION_FIELDS = ("mirostat", "mirostat_eta", "mirostat_tau", "num_ctx", "num_gpu", "num_thread", "num_predict",
                 "repeat_last_n", "repeat_penalty", "temperature", "seed", "stop", "tfs_z", "top_k", "top_p")


def call_options(temperature=None, seed=None):
    """The model's own settings, with this call's temperature and seed."""
    base = getattr(llm, "llm", llm)  # the eval wraps the model in a call counter
    options = {field: getattr(base, field, None) for field in OPTION_FIELDS}
    if temperature is not None:
        options["temperature"] = temperature
    if seed is not None:
        options["seed"] = seed
    return options


def ask_json(prompt, temperature=None, seed=None):
    """Send the prompt; return (parsed object or None, raw answer)."""
    if temperature is None and seed is None:
        raw = llm.invoke(prompt)
    else:
        raw = llm.invoke(prompt, options=call_options(temperature, seed))
    return parse_json(raw), raw
