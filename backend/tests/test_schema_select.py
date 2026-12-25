"""Step 9: join paths, the selector's repair step, and reading the model's JSON."""
from services.chess.llm import parse_json
from services.chess.schema_graph import SchemaGraph
from services.chess.schema_select import build_prompt, repair


def c(table, column, type_="VARCHAR(32)", pk=False, ref="", description=""):
    return {"table": table, "column": column, "type": type_, "primary_key": pk, "references": ref,
            "description": description}


COLUMNS = [
    c("customers", "customer_id", pk=True), c("customers", "customer_state", "CHAR(2)"),
    c("customers", "customer_zip_code_prefix", "VARCHAR(5)"),
    c("orders", "order_id", pk=True), c("orders", "customer_id", ref="customers.customer_id"),
    c("orders", "order_status", "VARCHAR(20)", description="Status of the order."),
    c("order_items", "order_id", pk=True, ref="orders.order_id"), c("order_items", "seller_id", ref="sellers.seller_id"),
    c("order_items", "price", "NUMERIC"),
    c("sellers", "seller_id", pk=True), c("sellers", "seller_state", "CHAR(2)"),
    c("sellers", "seller_zip_code_prefix", "VARCHAR(5)"),
    c("geolocation", "geolocation_zip_code_prefix", "VARCHAR(5)"),
]


def graph():
    return SchemaGraph(COLUMNS)


def test_join_path_fills_in_the_tables_between():
    assert graph().path("customers", "order_items") == {"customers", "orders", "order_items"}
    assert graph().join_tables({"customers", "sellers"}) == {"customers", "orders", "order_items", "sellers"}


def test_geolocation_is_never_a_bridge():
    # customers -> geolocation -> sellers would be shorter, but it multiplies rows
    assert "geolocation" not in graph().path("customers", "sellers")
    assert graph().path("customers", "geolocation") == {"customers", "geolocation"}


def test_join_keys_and_conditions():
    g = graph()
    assert g.join_keys({"orders", "customers"}) == {"orders.customer_id", "customers.customer_id"}
    assert g.joins({"orders", "order_items"}) == ["order_items.order_id = orders.order_id"]


def test_repair_drops_unknown_names_and_adds_join_keys():
    g = graph()
    shown_tables = {"customers", "orders", "order_items"}
    shown_columns = {"customers.customer_state", "order_items.price", "orders.order_status",
                     "customers.customer_id", "orders.customer_id", "orders.order_id", "order_items.order_id"}
    answer = {"tables": ["customers", "order_items", "made_up"],
              "columns": ["customers.customer_state", "order_items.price", "customers.geolocation_state"]}
    tables, columns = repair(answer, shown_tables, shown_columns, g)
    assert tables == {"customers", "orders", "order_items"}
    assert columns == {"customers.customer_state", "order_items.price", "customers.customer_id",
                       "orders.customer_id", "orders.order_id", "order_items.order_id"}


def test_repair_gives_up_when_no_shown_column_is_named():
    assert repair({"tables": ["orders"], "columns": []}, {"orders"}, {"orders.order_id"}, graph()) is None
    assert repair(None, {"orders"}, {"orders.order_id"}, graph()) is None


def test_prompt_shows_descriptions_hints_and_joins():
    hints = [{"table": "orders", "column": "order_status", "value": "canceled"}]
    prompt = build_prompt("How many orders were cancelled?", {"orders", "customers"},
                          {"orders.order_status", "orders.customer_id", "customers.customer_id"}, graph(), hints)
    assert ("orders.order_status (VARCHAR(20)): Status of the order. "
            "Stored values like words in the question: 'canceled'") in prompt
    assert "orders.customer_id = customers.customer_id" in prompt
    assert prompt.count("<<") == 0 and "How many orders were cancelled?" in prompt


def test_parse_json_reads_objects_only():
    assert parse_json('{"tables": ["orders"]}') == {"tables": ["orders"]}
    assert parse_json('Sure! {"sql": "SELECT 1"} done') == {"sql": "SELECT 1"}
    assert parse_json('["orders"]') is None
    assert parse_json("not json") is None
