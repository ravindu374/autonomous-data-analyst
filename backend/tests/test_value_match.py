"""Step 8: search terms, the paper's filters, and the hint format."""
import numpy as np

from services.chess.value_index import ValueIndex, fingerprints, normalize
from services.chess.value_match import format_hint, match_values, search_terms


def letter_vectors(texts):
    """A stand-in for the embedding model: letter counts, unit length."""
    out = []
    for text in texts:
        v = np.zeros(27, dtype=np.float32)
        for ch in normalize(text):
            v[ord(ch) - 97 if "a" <= ch <= "z" else 26] += 1
        out.append(v / (np.linalg.norm(v) or 1))
    return out


def small_index():
    return ValueIndex(*fingerprints({
        ("payments", "payment_type"): ["credit_card", "debit_card", "boleto", "voucher"],
        ("orders", "order_status"): ["canceled", "delivered", "shipped"],
        ("closed_deals", "lead_type"): ["online_medium", "online_big", "offline"],
    }))


def test_search_terms_are_the_keyword_and_its_halves():
    assert search_terms("online medium businesses") == [
        "online medium businesses", "online", "medium businesses", "online medium", "businesses",
    ]
    assert search_terms("  debit   card ") == ["debit card", "debit", "card"]
    assert "paid_search" in search_terms("origin = 'paid_search'")


def test_matches_spelling_variants_and_drops_near_misses():
    hints = match_values(["debit card"], index=small_index(), embed_fn=letter_vectors)
    assert [format_hint(h) for h in hints] == ["payments.payment_type = 'debit_card'"]
    hints = match_values(["cancelled"], index=small_index(), embed_fn=letter_vectors)
    assert [h["value"] for h in hints] == ["canceled"]


def test_a_half_of_the_keyword_can_find_the_value():
    hints = match_values(["online medium businesses"], index=small_index(), embed_fn=letter_vectors)
    assert hints[0]["value"] == "online_medium" and hints[0]["term"] == "online medium"


def test_no_keywords_or_no_match_gives_no_hints():
    assert match_values([], index=small_index(), embed_fn=letter_vectors) == []
    assert match_values(["xyzzy"], index=small_index(), embed_fn=letter_vectors) == []


def test_hint_quotes_are_escaped_for_sql():
    hint = {"table": "customers", "column": "customer_city", "value": "pau d'arco"}
    assert format_hint(hint) == "customers.customer_city = 'pau d''arco'"
