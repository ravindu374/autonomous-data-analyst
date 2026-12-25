r"""Step 8 timing: when does the LSH index beat checking every value? No model is used.

Run it from the backend folder:
    .\venv\Scripts\python.exe -m eval.time_value_lookup

Three ways to find the 10 stored values most like a search term:
- LSH: the index's candidates only, ranked by MinHash Jaccard (what the app uses);
- every fingerprint: MinHash Jaccard against all values (numpy, no index);
- every value, edit similarity: difflib against all values (the plain way).
Sizes: parts of the real 17,570 values, and bigger sets made by adding real
values from columns the index skips (review messages, zip codes, ids).
Also reported: the share of values LSH hands back as candidates, and how
often its top 10 is the same as the exact top 10 by Jaccard.
"""
import json
import random
import sys
import time

import numpy as np
from sqlalchemy import text

from database.db import engine
from eval.run_eval import RESULTS
from services.chess import value_index as vi
from services.chess.value_match import edit_similarity, search_terms

SIZES = [2_000, 8_000, 17_570, 50_000]
TERMS = 40
DIFFLIB_TERMS = 10  # difflib on every value is slow; fewer terms keep the run short


def filler(n_needed):
    """Real values from skipped columns, to grow the index past its real size."""
    queries = ['SELECT DISTINCT review_comment_message FROM order_reviews WHERE review_comment_message IS NOT NULL',
               'SELECT DISTINCT customer_zip_code_prefix FROM customers',
               'SELECT DISTINCT customer_unique_id FROM customers']
    out = []
    with engine.connect() as conn:
        for q in queries:
            out += [("filler", "filler", v) for (v,) in conn.execute(text(q))]
            if len(out) >= n_needed:
                break
    return out[:n_needed]


def jaccard_top(hashvalues, fingerprint, top_n=10):
    similarity = (hashvalues == fingerprint).mean(axis=1)
    return set(np.argsort(-similarity, kind="stable")[:top_n].tolist())


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    random.seed(0)
    real = vi.load()
    keywords = json.loads((RESULTS / "keywords_dev.json").read_text(encoding="utf-8"))["questions"]
    terms = sorted({t for q in keywords for k in q["keywords"] for t in search_terms(k)})
    terms = random.sample(terms, TERMS)
    extra = filler(max(SIZES) - len(real.entries))
    extra_entries, extra_hashes = vi.fingerprints({("filler", "filler"): [v for _, _, v in extra]})

    rows = []
    for size in SIZES:
        if size <= len(real.entries):
            pick = sorted(random.sample(range(len(real.entries)), size))
            entries = [real.entries[i] for i in pick]
            hashvalues = real.hashvalues[pick]
        else:
            more = size - len(real.entries)
            entries = real.entries + extra_entries[:more]
            hashvalues = np.vstack([real.hashvalues, extra_hashes[:more]])
        start = time.perf_counter()
        index = vi.ValueIndex(entries, hashvalues)
        build = time.perf_counter() - start

        fingerprints, lsh_ms, all_ms, shares, same = [], [], [], [], 0
        for term in terms:
            fp = vi.MinHash(num_perm=vi.NUM_PERM, scheme=vi.SCHEME)
            fp.update_batch([p.encode("utf8") for p in sorted(vi.shingles(term))])
            fingerprints.append(fp)
            t = time.perf_counter()
            hits = index.query(term, top_n=10)
            lsh_ms.append((time.perf_counter() - t) * 1000)
            t = time.perf_counter()
            exact = jaccard_top(hashvalues, fp.hashvalues)
            all_ms.append((time.perf_counter() - t) * 1000)
            shares.append(len(index.lsh.query(fp)) / size)
            exact_values = {entries[i][2] for i in exact}
            same += {h["value"] for h in hits} == exact_values
        values = [e[2] for e in entries]
        t = time.perf_counter()
        for term in terms[:DIFFLIB_TERMS]:
            sorted(values, key=lambda v: -edit_similarity(term, v))[:10]
        difflib_ms = (time.perf_counter() - t) * 1000 / DIFFLIB_TERMS

        row = {"values": size, "lsh_build_s": round(build, 2),
               "lsh_ms": round(float(np.mean(lsh_ms)), 2), "every_fingerprint_ms": round(float(np.mean(all_ms)), 2),
               "every_value_difflib_ms": round(difflib_ms, 1),
               "candidate_share": round(float(np.mean(shares)), 3), "lsh_top10_same_as_exact": f"{same}/{len(terms)}"}
        rows.append(row)
        print(f"{size:>7,} values: LSH {row['lsh_ms']:>6} ms | every fingerprint {row['every_fingerprint_ms']:>6} ms | "
              f"every value (difflib) {row['every_value_difflib_ms']:>8} ms | candidates {row['candidate_share']:.1%} | "
              f"LSH top 10 = exact {row['lsh_top10_same_as_exact']} | LSH build {row['lsh_build_s']} s")

    out = RESULTS / "value_lookup_timing.json"
    out.write_text(json.dumps({"terms": TERMS, "difflib_terms": DIFFLIB_TERMS, "rows": rows}, indent=2), encoding="utf-8")
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
