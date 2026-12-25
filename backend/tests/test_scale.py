"""Step 13: the decoy schema, the loader's helpers and the per-database index names.

None of these need Postgres, Chroma or the sample database files."""
import re

from database import db
from database.load_scale import DECOY_KEYS, DECOY_SQL, csv_batches, decoy_tables, snake
from database.schema_extractor import TABLE_DESCRIPTIONS


def test_snake_case_names():
    assert snake("InvoiceLineId") == "invoice_line_id"
    assert snake("SupportRepId") == "support_rep_id"
    assert snake("BillingPostalCode") == "billing_postal_code"
    assert snake("film_actor") == "film_actor"


def test_decoy_schema_size_and_names():
    tables = decoy_tables()
    assert len(tables) == 26
    assert sum(len(columns) for _, columns in tables) == 148
    names = {t for t, _ in tables}
    assert all(t.startswith(("music_", "dvd_")) for t in names)
    assert not names & set(TABLE_DESCRIPTIONS)  # no clash with the 11 Olist tables


def test_every_decoy_table_and_column_is_described():
    text = DECOY_SQL.read_text(encoding="utf-8")
    described_tables = set(re.findall(r"COMMENT ON TABLE (\w+) IS '(?:[^']|'')+';", text))
    described_columns = set(re.findall(r"COMMENT ON COLUMN (\w+\.\w+) IS '(?:[^']|'')+';", text))
    tables = decoy_tables()
    assert described_tables == {t for t, _ in tables}
    assert described_columns == {f"{t}.{c}" for t, columns in tables for c in columns}


def test_decoy_links_stay_inside_their_own_database():
    for line in DECOY_KEYS.read_text(encoding="utf-8").splitlines():
        m = re.match(r"ALTER TABLE (\w+) ADD FOREIGN KEY \(\w+\) REFERENCES (\w+) ", line)
        if m:
            assert m.group(1).split("_")[0] == m.group(2).split("_")[0]


def test_copy_keeps_empty_text_apart_from_missing_values():
    (buf,) = list(csv_batches([(1, None, "", "a,b", 2.5)]))
    assert buf.getvalue() == '"1",,"","a,b","2.5"\n'


def test_index_names_per_database(monkeypatch):
    monkeypatch.setattr(db, "DB_NAME", "olist")
    assert db.index_name("columns") == "columns"
    monkeypatch.setattr(db, "DB_NAME", "olist_scale")
    assert db.index_name("columns") == "columns_olist_scale"
    assert db.index_name("values") == "values_olist_scale"
