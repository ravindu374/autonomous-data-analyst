"""Tests for eval/scoring.py. Run from the backend folder:
    .\\venv\\Scripts\\python.exe -m pytest eval -q
"""
from decimal import Decimal

from eval.scoring import columns_used, error_label, rows_match, tables_used, text_values, value_conditions

GOLD = [("SP", 41746), ("RJ", 12852)]


def test_same_rows_in_any_order_match():
    assert rows_match(GOLD, [("RJ", 12852), ("SP", 41746)])


def test_columns_in_any_order_match():
    assert rows_match(GOLD, [(41746, "SP"), (12852, "RJ")])


def test_numbers_are_rounded_to_two_decimals():
    assert rows_match([(Decimal("4.0864"),)], [(Decimal("4.09"),)])
    assert rows_match([(4.0864,)], [("4.09",)])
    assert not rows_match([(Decimal("4.0864"),)], [(Decimal("4.1"),)])


def test_a_number_written_as_text_counts_as_a_number():
    assert rows_match([(Decimal("2017"), 45101)], [("2017", 45101)])


def test_extra_columns_only_pass_the_relaxed_score():
    pred = [("SP", "Sao Paulo", 41746), ("RJ", "Rio", 12852)]
    assert not rows_match(GOLD, pred)
    assert rows_match(GOLD, pred, allow_extra_columns=True)


def test_missing_or_extra_rows_fail():
    assert not rows_match(GOLD, [("SP", 41746)])
    assert not rows_match(GOLD, GOLD + [("MG", 11635)])


def test_duplicate_rows_are_ignored_as_in_bird():
    assert rows_match(GOLD, GOLD + [("SP", 41746)])


def test_empty_or_narrower_answers_fail():
    assert not rows_match(GOLD, [])
    assert not rows_match(GOLD, [("SP",), ("RJ",)], allow_extra_columns=True)


def test_tables_used_skips_subquery_and_cte_names():
    sql = "WITH t AS (SELECT * FROM orders) SELECT * FROM t JOIN customers c ON true"
    assert tables_used(sql) == ["customers", "orders"]
    assert tables_used("this is not sql (") is None or tables_used("this is not sql (") == []


SCHEMA = {
    "orders": {"order_id": "TEXT", "customer_id": "TEXT", "order_status": "TEXT"},
    "customers": {"customer_id": "TEXT", "customer_state": "TEXT"},
    "order_items": {"order_id": "TEXT", "price": "NUMERIC"},
}


def test_columns_used_resolves_aliases_and_unqualified_columns():
    sql = ("SELECT customer_state, COUNT(*) FROM orders o JOIN customers c ON c.customer_id = o.customer_id "
           "WHERE order_status = 'delivered' GROUP BY customer_state")
    assert columns_used(sql, SCHEMA) == {
        "customers.customer_state", "customers.customer_id", "orders.customer_id", "orders.order_status",
    }


def test_columns_used_looks_inside_subqueries():
    sql = ("SELECT COUNT(*) FROM orders o WHERE NOT EXISTS "
           "(SELECT 1 FROM order_items oi WHERE oi.order_id = o.order_id)")
    assert columns_used(sql, SCHEMA) == {"orders.order_id", "order_items.order_id"}


VALUE_SCHEMA = {
    "orders": {"order_id": "VARCHAR(32)", "order_status": "VARCHAR(20)", "order_purchase_timestamp": "TIMESTAMP"},
    "payments": {"order_id": "VARCHAR(32)", "payment_type": "VARCHAR(20)", "payment_value": "NUMERIC(10, 2)"},
}


def test_value_conditions_find_text_filters_only():
    sql = ("SELECT COUNT(*) FROM orders o JOIN payments p ON p.order_id = o.order_id "
           "WHERE o.order_status = 'canceled' AND p.payment_type IN ('debit_card', 'voucher') "
           "AND LOWER(order_status) <> 'shipped' AND p.payment_value > 100 "
           "AND o.order_purchase_timestamp >= '2018-01-01'")
    assert value_conditions(sql, VALUE_SCHEMA) == {
        ("orders.order_status", "canceled"), ("orders.order_status", "shipped"),
        ("payments.payment_type", "debit_card"), ("payments.payment_type", "voucher"),
    }


def test_text_values_skip_dates_numbers_and_time_spans():
    sql = ("SELECT 1 FROM orders WHERE order_status = 'delivered' AND order_purchase_timestamp >= '2017-01-01' "
           "AND order_approved_at > order_purchase_timestamp + INTERVAL '2 days'")
    assert text_values(sql) == {"delivered"}


GOLD_SQL = "SELECT COUNT(*) FROM payments WHERE payment_type = 'credit_card'"


def test_error_labels():
    assert error_label("BLOCKED: Empty query.", GOLD_SQL, "", ["payments"]) == "blocked"
    assert error_label("column oi.quantity does not exist", GOLD_SQL, "x", ["payments"]) == "made_up_column"
    assert error_label('relation "sales" does not exist', GOLD_SQL, "x", ["payments"]) == "made_up_table"
    assert error_label("syntax error at or near", GOLD_SQL, "x", ["payments"]) == "sql_error"
    assert error_label(None, GOLD_SQL, "SELECT COUNT(*) FROM orders", ["orders"]) == "table_not_retrieved"
    assert error_label(None, GOLD_SQL, "SELECT COUNT(*) FROM orders", ["orders", "payments"]) == "wrong_table"
    wrong_value = "SELECT COUNT(*) FROM payments WHERE payment_type = 'credit card'"
    assert error_label(None, GOLD_SQL, wrong_value, ["payments"]) == "wrong_value"
    wrong_logic = "SELECT COUNT(DISTINCT order_id) FROM payments WHERE payment_type = 'credit_card'"
    assert error_label(None, GOLD_SQL, wrong_logic, ["payments"]) == "wrong_logic"
    no_filter = "SELECT COUNT(*) FROM payments WHERE payment_installments > 1"
    assert error_label(None, GOLD_SQL, no_filter, ["payments"]) == "wrong_logic"
