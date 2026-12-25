"""Step 8 of the CHESS upgrade: matching the question's keywords to stored values.

The output is a list of hints such as payments.payment_type = 'debit_card',
which tell the SQL writer the exact spelling a filter needs.

For each keyword, as in the paper's code (retrieve_entity.py in
github.com/ShayanTalaei/CHESS):
1. search terms: the keyword, plus its two halves at every space
   ("online medium businesses" -> "online", "medium businesses",
   "online medium", "businesses");
2. the value index (Step 7) gives up to 10 similar spellings per term;
3. edit similarity (difflib ratio, 0 to 1) must be at least 0.3;
4. meaning similarity (cosine of the two embeddings) must be at least 0.6;
5. within each column, only values within 90% of that column's best edit
   similarity are kept, then within 90% of the best meaning similarity.

The paper embeds with OpenAI's text-embedding-3-small; this uses the MiniLM
model already used for the column index, run locally. Text is cleaned the
same way as in Step 7 (lower case, no accents, "_" read as a space).
Matching handles spelling ("debit card" -> 'debit_card'), not meaning:
"Sao Paulo state" cannot become 'SP'. The column descriptions cover that.
"""
import difflib
from collections import defaultdict

import numpy as np

from services.chess import value_index
from services.chess.value_index import normalize

LSH_TOP_N = 10
EDIT_THRESHOLD = 0.3
EMBED_THRESHOLD = 0.6
KEEP_SHARE = 0.9

CACHE_LIMIT = 20_000  # about 30 MB of vectors

_minilm = None
_cache = {}


def _minilm_vectors(texts, batch_size=64):
    """MiniLM vectors from Chroma's own copy of the model, padded only to the longest text.

    Chroma pads every text to 256 tokens; values here are 2 to 5 tokens, so
    padding to the longest in the batch gives the same vectors (padding is
    masked out) several times faster.
    """
    global _minilm
    if _minilm is None:
        from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import ONNXMiniLM_L6_V2
        model = ONNXMiniLM_L6_V2()
        model._download_model_if_not_exists()  # already on disk after the column index was built
        tokenizer = model.tokenizer
        tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")  # to the longest text, not 256
        _minilm = (tokenizer, model.model)
    tokenizer, session = _minilm
    out = []
    for i in range(0, len(texts), batch_size):
        encoded = tokenizer.encode_batch(texts[i:i + batch_size])
        ids = np.array([e.ids for e in encoded], dtype=np.int64)
        mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
        hidden = session.run(None, {"input_ids": ids, "attention_mask": mask,
                                    "token_type_ids": np.zeros_like(ids)})[0]
        pooled = (hidden * mask[..., None]).sum(1) / np.clip(mask.sum(1, keepdims=True), 1e-9, None)
        out.append(pooled.astype(np.float32))
    vectors = np.concatenate(out)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def embed(texts):
    """Unit-length MiniLM vectors, so a dot product is the cosine similarity.

    Texts seen before come from a cache; the rest are embedded in one call.
    """
    missing = list(dict.fromkeys(t for t in texts if t not in _cache))
    if missing:
        if len(_cache) + len(missing) > CACHE_LIMIT:
            _cache.clear()
        _cache.update(zip(missing, _minilm_vectors(missing)))
    return [_cache[t] for t in texts]


def search_terms(keyword):
    """The keyword, the value after '=' if any, and its two halves at every space."""
    keyword = " ".join(str(keyword).split())
    terms = [keyword]
    if "=" in keyword:
        terms.append(keyword.split("=", 1)[1].strip(" '\""))
    words = keyword.split(" ")
    for i in range(1, len(words)):
        terms += [" ".join(words[:i]), " ".join(words[i:])]
    seen, unique = set(), []
    for term in terms:
        if term and term.lower() not in seen:
            seen.add(term.lower())
            unique.append(term)
    return unique


def edit_similarity(a, b):
    return difflib.SequenceMatcher(None, normalize(a), normalize(b)).ratio()


def match_values(keywords, index=None, embed_fn=None):
    """Hints for the stored values the keywords seem to name, best first."""
    index = index or value_index.load()
    embed_fn = embed_fn or embed
    candidates = {}  # keyword -> spellings that pass the edit filter
    for keyword in keywords:
        found = []
        for term in search_terms(keyword):
            for hit in index.query(term, top_n=LSH_TOP_N):
                edit = edit_similarity(term, hit["value"])
                if edit >= EDIT_THRESHOLD:
                    found.append({**hit, "keyword": keyword, "term": term, "edit": round(edit, 3)})
        candidates[keyword] = found

    # One embedding call for the whole question.
    texts = sorted({f["term"] for found in candidates.values() for f in found}
                   | {normalize(f["value"]) for found in candidates.values() for f in found})
    vectors = dict(zip(texts, embed_fn(texts))) if texts else {}

    hints = {}
    for found in candidates.values():
        for f in found:
            f["embedding"] = round(float(vectors[f["term"]] @ vectors[normalize(f["value"])]), 3)
        groups = defaultdict(list)
        for f in found:
            if f["embedding"] >= EMBED_THRESHOLD:
                groups[(f["table"], f["column"])].append(f)
        for group in groups.values():
            best_edit = max(f["edit"] for f in group)
            group = [f for f in group if f["edit"] >= KEEP_SHARE * best_edit]
            best_meaning = max(f["embedding"] for f in group)
            for f in group:
                if f["embedding"] >= KEEP_SHARE * best_meaning:
                    key = (f["table"], f["column"], f["value"])
                    if key not in hints or (f["edit"], f["embedding"]) > (hints[key]["edit"], hints[key]["embedding"]):
                        hints[key] = {k: f[k] for k in ("table", "column", "value", "keyword", "term", "edit", "embedding")}
    return sorted(hints.values(), key=lambda h: (-h["edit"], -h["embedding"], h["table"], h["column"], h["value"]))


def format_hint(hint):
    """payments.payment_type = 'debit_card'"""
    value = str(hint["value"]).replace("'", "''")
    return f"{hint['table']}.{hint['column']} = '{value}'"
