"""Step 7: which columns get indexed, how values are cut, and lookups in a small index."""
from services.chess.value_index import ValueIndex, fingerprints, normalize, shingles, size_ok, skip_reason


def col(name, type_="VARCHAR(50)", primary_key=False):
    return {"table": "t", "column": name, "type": type_, "primary_key": primary_key, "references": ""}


def test_normalize_drops_case_accents_and_underscores():
    assert normalize("  São_Paulo ") == "sao paulo"
    assert normalize("credit_card") == "credit card"


def test_short_values_are_one_piece():
    assert shingles("SP") == {"sp"}
    assert shingles("") == set()
    assert shingles("Abcd") == {"abc", "bcd"}


def test_skip_rules_follow_the_paper_plus_zip_codes():
    assert skip_reason(col("customer_unique_id")) == "name has '_id'"
    assert skip_reason(col("customer_zip_code_prefix")) == "name has 'zip'"
    assert skip_reason(col("order_status", primary_key=True)) == "primary key"
    assert skip_reason(col("order_purchase_timestamp", "TIMESTAMP")) == "not text"
    assert skip_reason(col("customer_state", "CHAR(2)")) is None
    assert skip_reason(col("review_comment_message", "TEXT")) is None


def test_size_test_uses_the_papers_limits():
    assert size_ok("customer_city", 4119, 46554)                    # short values
    assert not size_ok("review_comment_message", 36159, 2738844)     # long free text
    assert size_ok("notes", 99, 50000)                               # few values, however long
    assert size_ok("product_category_name", 200000, 4_000_000)       # a name column
    assert not size_ok("anything", 0, 0)


def small_index():
    values = {
        ("payments", "payment_type"): ["credit_card", "debit_card", "boleto", "voucher"],
        ("orders", "order_status"): ["canceled", "delivered", "shipped"],
        ("customers", "customer_state"): ["SP", "RJ"],
    }
    return ValueIndex(*fingerprints(values))


def test_lookup_matches_spelling_variants():
    index = small_index()
    top = index.query("debit card")[0]
    assert (top["column"], top["value"], top["jaccard"]) == ("payment_type", "debit_card", 1.0)
    assert index.query("cancelled")[0]["value"] == "canceled"
    assert index.query("sp")[0]["value"] == "SP"


def test_lookup_of_nothing_finds_nothing():
    assert small_index().query("") == []
