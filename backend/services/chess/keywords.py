"""Step 6 of the CHESS upgrade: keyword extraction.

CHESS's Information Retriever starts by asking a cheap model for the
keywords, key phrases and named entities in the question (the paper uses
gpt-4o-mini; here it is qwen2.5:3b, run locally by Ollama). Each keyword is
then searched on its own, so a small detail such as "states" gets its own
search instead of being drowned out by the rest of the question.

The prompt follows the structure of the paper's template (objective,
instructions, three worked examples, the task). Its examples come from
unrelated databases, so no Olist question leaks into it. CHESS asks for a
Python list; this asks for JSON, which Ollama can enforce.
"""
import ast
import json
import os
import re

from langchain_ollama import OllamaLLM

KEYWORD_MODEL = os.getenv("KEYWORD_MODEL", "qwen2.5:3b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")

# The small model runs on the CPU by default (KEYWORD_NUM_GPU=0). On a 6 GB GPU
# it cannot sit next to llama3, so Ollama swapped the two on every question:
# chess_v1 (GPU) took 6.3 s for keywords and 14.6 s for selection; chess_v2
# (CPU) took 3.8 s and 6.5 s, 28.1 -> 17.2 s per question. CPU keywords differ
# from GPU ones on 5 of 40 dev questions, but the free filter covers the same
# gold tables and columns. Set KEYWORD_NUM_GPU="" to let Ollama choose (GPU).
_num_gpu = os.getenv("KEYWORD_NUM_GPU", "0")

llm = OllamaLLM(
    model=KEYWORD_MODEL,
    base_url=OLLAMA_URL,
    temperature=0,
    seed=0,
    format="json",
    num_predict=200,  # a keyword list is short; stops a run-on answer
    num_gpu=int(_num_gpu) if _num_gpu not in (None, "") else None,
)

PROMPT = """Objective: pick out the keywords, key phrases and named entities in a question about a database.
They will be used to search the database's column descriptions and stored values, so they must be the
words that point to tables, columns or values.

Instructions:
1. Read the question carefully. Look for named entities (places, categories, statuses, methods and the
   like), the things being counted or measured, and any conditions or time periods.
2. Keep the question's own wording. Do not translate, explain or add words.
3. When a key phrase has important words that could be searched on their own, list the phrase and
   those words, for example "credit card payments", "credit card", "payments".
4. Leave out words that only shape the answer, such as "how many", "show", "list" or "which".

Example 1
Question: "Which library branch lent the most children's books in March 2023?"
{"keywords": ["library branch", "branch", "lent", "most", "children's books", "books", "March 2023"]}

Example 2
Question: "What is the average stay in days for patients admitted through the emergency department?"
{"keywords": ["average stay", "stay", "days", "patients", "admitted", "emergency department"]}

Example 3
Question: "How many flights operated by Blue Sky Airlines were cancelled because of weather?"
{"keywords": ["flights", "operated by", "Blue Sky Airlines", "cancelled", "weather"]}

Task: list the keywords for this question.
Question: "<<QUESTION>>"

Answer with JSON only, in the form {"keywords": [...]}."""


def parse_keywords(text):
    """The keyword list from the model's answer; [] if none can be read.

    Accepts {"keywords": [...]}, a bare list, or a Python list (CHESS's own
    format), with or without a code fence. Drops blanks and repeats.
    """
    text = re.sub(r"```(?:json|python)?", "", text or "").strip()
    found = None
    try:
        found = json.loads(text)
    except ValueError:
        match = re.search(r"\[.*\]", text, re.DOTALL)
        if match:
            try:
                found = ast.literal_eval(match.group(0))
            except (ValueError, SyntaxError):
                found = None
    if isinstance(found, dict):
        found = found.get("keywords")
    if not isinstance(found, list):
        return []
    keywords, seen = [], set()
    for item in found:
        word = str(item).strip() if isinstance(item, (str, int, float)) else ""
        if word and word.lower() not in seen:
            seen.add(word.lower())
            keywords.append(word)
    return keywords


def extract_keywords(question):
    """Ask the small model for the question's keywords. Returns (keywords, raw answer)."""
    raw = llm.invoke(PROMPT.replace("<<QUESTION>>", question))
    return parse_keywords(raw), raw
