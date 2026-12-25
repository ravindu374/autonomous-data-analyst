r"""Step 7 of the CHESS upgrade: the value index.

CHESS's Information Retriever looks the question's keywords up among the
values stored in the database, so "debit card" can be matched to the stored
value 'debit_card' (Step 8). Comparing every keyword with every stored value
gets slow as a database grows, so the values go into a MinHash LSH index,
built once, offline:

- a value is cut into 3-letter pieces ("deb", "ebi", "bit", ...);
- a MinHash turns those pieces into 100 numbers, a fingerprint where two
  values share about as many numbers as they share pieces (their Jaccard
  similarity);
- LSH files each value under its numbers, so a lookup only checks the values
  that share a number with the keyword, instead of all of them.

Settings follow the paper's code (github.com/ShayanTalaei/CHESS,
src/database_utils/db_values): 100 numbers, 3-letter pieces, LSH threshold
0.01, the top 10 by estimated Jaccard. Text columns only; keys and columns
whose names look like ids, urls, emails, dates and the like are skipped; a
column's values are kept if it has under 100 different values, or under
2,000,000 characters in all with an average under 25, or "name" in its name
and under 5,000,000 characters.

Changes for this database, each for a reason:
- values and keywords are lower-cased, accents removed and "_" read as a
  space before cutting, because Olist stores 'credit_card' and 'sao paulo'
  while people type "credit card" and "São Paulo" (the paper cuts raw text);
- a value shorter than 3 letters ('SP') is one piece instead of none, so it
  can still be found;
- zip code prefixes are skipped: they are codes, not words, and numbers in a
  question would otherwise match them;
- Postgres VARCHAR and CHAR columns count as text (the paper reads SQLite TEXT);
- the file keeps the fingerprints and rebuilds the LSH tables when loaded,
  which keeps it small.

Build (or rebuild) from the backend folder; no model is used:
    .\venv\Scripts\python.exe -m services.chess.value_index
"""
import json
import pickle
import time
import unicodedata
from pathlib import Path

import numpy as np
from datasketch import LeanMinHash, MinHash, MinHashLSH
from sqlalchemy import text

from database.db import engine, index_name
from services.chess.column_index import read_columns

NUM_PERM = 100
NGRAM = 3
THRESHOLD = 0.01
TOP_N = 10
SCHEME = "affine32"  # datasketch 2.x hashing scheme; saved fingerprints must be read with the same one
SKIP_WORDS = ["_id", " id", "url", "email", "web", "time", "phone", "date", "address", "zip"]
# values.pkl and value_index_step7.json for olist; other databases get their own (Step 13)
INDEX_FILE = Path(__file__).resolve().parents[2] / "chess_index" / f"{index_name('values')}.pkl"
STATS_FILE = Path(__file__).resolve().parents[2] / "eval" / "results" / f"{index_name('value_index_step7')}.json"


def normalize(value):
    """'São_Paulo ' -> 'sao paulo'."""
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return " ".join(value.lower().replace("_", " ").split())


def shingles(value):
    """The 3-letter pieces of a value; a shorter value is one piece."""
    value = normalize(value)
    if len(value) < NGRAM:
        return {value} if value else set()
    return {value[i:i + NGRAM] for i in range(len(value) - NGRAM + 1)}


def skip_reason(column):
    """Why a column is left out by its type or name, or None to measure its size."""
    if not any(t in column["type"].upper() for t in ("CHAR", "TEXT")):
        return "not text"
    if column["primary_key"]:
        return "primary key"
    name = column["column"]
    for word in SKIP_WORDS:
        if word in name.lower():
            return f"name has '{word.strip()}'"
    if name.endswith("Id"):
        return "name ends in Id"
    return None


def size_ok(name, distinct, total_length):
    """The paper's size test for keeping a column's values."""
    if not distinct:
        return False
    average = total_length / distinct
    return (("name" in name.lower() and total_length < 5_000_000)
            or (total_length < 2_000_000 and average < 25)
            or distinct < 100)


def collect_values():
    """Which columns are indexed and why, and the distinct values of those that are."""
    plan, values = [], {}
    with engine.connect() as conn:
        for col in read_columns():
            table, name = col["table"], col["column"]
            row = {"column": f"{table}.{name}", "type": col["type"]}
            reason = skip_reason(col)
            if reason is None:
                distinct, total = conn.execute(text(
                    f'SELECT COUNT(v), COALESCE(SUM(LENGTH(v)), 0) FROM '
                    f'(SELECT DISTINCT "{name}" AS v FROM "{table}" WHERE "{name}" IS NOT NULL) s'
                )).one()
                row.update(distinct=distinct, total_length=total)
                if size_ok(name, distinct, total):
                    values[(table, name)] = [v for (v,) in conn.execute(text(
                        f'SELECT DISTINCT "{name}" FROM "{table}" WHERE "{name}" IS NOT NULL ORDER BY 1'
                    ))]
                else:
                    reason = "too long (size test)"
            row["indexed"] = reason is None
            row["reason"] = reason or ""
            plan.append(row)
    return plan, values


def fingerprints(values):
    """{(table, column): [values]} -> (entries, hashvalues). No database needed."""
    entries, pieces = [], []
    for (table, column), found in sorted(values.items()):
        for value in found:
            parts = shingles(value)
            if parts:
                entries.append((table, column, value))
                pieces.append([p.encode("utf8") for p in sorted(parts)])
    minhashes = MinHash.bulk(pieces, num_perm=NUM_PERM, scheme=SCHEME)
    hashvalues = np.array([m.hashvalues for m in minhashes], dtype=np.uint64).reshape(-1, NUM_PERM)
    return entries, hashvalues


class ValueIndex:
    def __init__(self, entries, hashvalues):
        self.entries = entries
        self.hashvalues = hashvalues
        self.lsh = MinHashLSH(threshold=THRESHOLD, num_perm=NUM_PERM)
        with self.lsh.insertion_session() as session:
            for i, row in enumerate(hashvalues):
                session.insert(i, LeanMinHash(seed=1, hashvalues=row, scheme=SCHEME))

    def query(self, keyword, top_n=TOP_N):
        """The stored values most like keyword: LSH candidates ranked by estimated Jaccard."""
        parts = shingles(keyword)
        if not parts:
            return []
        fingerprint = MinHash(num_perm=NUM_PERM, scheme=SCHEME)
        fingerprint.update_batch([p.encode("utf8") for p in sorted(parts)])
        found = np.array(sorted(self.lsh.query(fingerprint)), dtype=np.int64)
        if not len(found):
            return []
        similarity = (self.hashvalues[found] == fingerprint.hashvalues).mean(axis=1)
        best = np.argsort(-similarity, kind="stable")[:top_n]
        return [
            {"table": self.entries[found[i]][0], "column": self.entries[found[i]][1],
             "value": self.entries[found[i]][2], "jaccard": round(float(similarity[i]), 3)}
            for i in best
        ]


_loaded = None


def load():
    """The saved index, read once per process."""
    global _loaded
    if _loaded is None:
        with open(INDEX_FILE, "rb") as f:
            data = pickle.load(f)
        if (data["num_perm"], data["ngram"], data["scheme"]) != (NUM_PERM, NGRAM, SCHEME):
            raise RuntimeError("The value index was built with other settings: rebuild it.")
        _loaded = ValueIndex(data["entries"], data["hashvalues"])
    return _loaded


def build(save_stats=True):
    """Collect the values, fingerprint them and save the index. Returns the stats.

    save_stats=False leaves the Step 7 stats file alone (the app's rebuild uses that)."""
    start = time.time()
    plan, values = collect_values()
    collected = time.time()
    entries, hashvalues = fingerprints(values)
    fingerprinted = time.time()
    index = ValueIndex(entries, hashvalues)
    finished = time.time()

    INDEX_FILE.parent.mkdir(exist_ok=True)
    with open(INDEX_FILE, "wb") as f:
        pickle.dump({"num_perm": NUM_PERM, "ngram": NGRAM, "scheme": SCHEME, "entries": entries, "hashvalues": hashvalues},
                    f, protocol=pickle.HIGHEST_PROTOCOL)
    load_start = time.time()
    with open(INDEX_FILE, "rb") as f:
        data = pickle.load(f)
    ValueIndex(data["entries"], data["hashvalues"])
    load_seconds = time.time() - load_start

    per_column = {f"{t}.{c}": len(v) for (t, c), v in sorted(values.items())}
    stats = {
        "settings": {"num_perm": NUM_PERM, "ngram": NGRAM, "threshold": THRESHOLD, "top_n": TOP_N,
                     "lsh_bands": index.lsh.b, "rows_per_band": index.lsh.r, "skip_words": SKIP_WORDS},
        "values": len(entries),
        "columns_indexed": len(per_column),
        "values_per_column": per_column,
        "seconds": {"collect": round(collected - start, 2), "fingerprint": round(fingerprinted - collected, 2),
                    "lsh": round(finished - fingerprinted, 2), "total": round(finished - start, 2),
                    "load_from_file": round(load_seconds, 2)},
        "file_mb": round(INDEX_FILE.stat().st_size / 1e6, 1),
        "columns": plan,
    }
    if save_stats:
        STATS_FILE.write_text(json.dumps(stats, indent=2), encoding="utf-8")
    return stats, index


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    stats, index = build()
    print(f"{'column':<52}{'distinct':>9}  result")
    for row in stats["columns"]:
        if row["reason"] == "not text":
            continue
        result = "indexed" if row["indexed"] else f"skipped: {row['reason']}"
        print(f"{row['column']:<52}{row.get('distinct', ''):>9}  {result}")
    s = stats["seconds"]
    print(f"\n{stats['values']:,} values from {stats['columns_indexed']} columns; "
          f"built in {s['total']} s (collect {s['collect']}, fingerprint {s['fingerprint']}, LSH {s['lsh']}); "
          f"file {stats['file_mb']} MB, loads in {s['load_from_file']} s")
    print(f"LSH: {stats['settings']['lsh_bands']} bands of {stats['settings']['rows_per_band']} number(s)")
    for keyword in ["debit card", "cancelled", "home decor", "online medium", "computers accessories", "São Paulo"]:
        top = index.query(keyword, top_n=3)
        print(f"  {keyword!r:<26} " + ", ".join(f"{h['column']}={h['value']!r} ({h['jaccard']})" for h in top))
    print(f"Saved {INDEX_FILE} and {STATS_FILE}")
