from functools import lru_cache

from sqlalchemy import inspect
from database.db import engine, QUERY_TIMEOUT_MS, QUERY_MAX_ROWS
from database.query_executor import run_query


TABLE_DESCRIPTIONS = {
    "customers": "stores customer personal and demographic information",
    "orders": "stores customer order transactions",
    "order_items": "stores one row per item in each order, with its product, seller, price and shipping cost",
    "products": "contains product details such as category, weight and size (no product name or price; prices are in order_items)",
    "payments": "stores payment transactions for each order including method and amount",
    "sellers": "stores the marketplace sellers and where they are located (city, state, zip code prefix)",
    "order_reviews": "stores customer review scores from 1 to 5 and review comments for each order",
    "category_translation": "translates the Portuguese product category names into English",
    "geolocation": "stores latitude and longitude for Brazilian zip code prefixes",
    "marketing_qualified_leads": "stores businesses that asked to become sellers and the marketing channel they came from",
    "closed_deals": "stores leads that signed up and became sellers, with their business segment and lead type"
}

TABLE_RELATIONSHIPS = {
    "orders": "Each order belongs to a customer via customer_id",
    "order_items": "Each order item belongs to an order via order_id and references a product via product_id",
    "payments": "Each payment is associated with an order via order_id",
    "customers": "Customers can have multiple orders",
    "products": "Products can appear in multiple order items",
    "sellers": "Each seller is linked to order items via seller_id",
    "order_reviews": "Each review belongs to an order via order_id",
    "category_translation": "Each Portuguese category name links to products via product_category_name",
    "geolocation": "Links to customers and sellers via the zip code prefix, with many rows per prefix",
    "marketing_qualified_leads": "Each lead can become one closed deal via mql_id",
    "closed_deals": "Each deal belongs to a lead via mql_id and may match a seller via seller_id"
}


@lru_cache(maxsize=None)
def _database_table_comments():
    inspector = inspect(engine)
    return {t: inspector.get_table_comment(t).get("text") or "" for t in inspector.get_table_names()}


def table_description(table):
    """TABLE_DESCRIPTIONS for the app's own tables; for any other table, the
    database's COMMENT ON TABLE text (Step 13: the decoy tables in olist_scale).
    The database is only asked when a table is not in TABLE_DESCRIPTIONS."""
    return TABLE_DESCRIPTIONS.get(table) or _database_table_comments().get(table, "")


def extract_schema():

    inspector = inspect(engine)

    schema_data = []

    tables = inspector.get_table_names()

    for table in tables:

        columns = inspector.get_columns(table)

        column_info = []

        for col in columns:
            column_info.append(f"{col['name']} ({col['type']})")

        description = table_description(table) or "contains structured data for business operations"

        relationship = TABLE_RELATIONSHIPS.get(
            table, "may relate to other tables through foreign keys"
        )

        schema_text = f"""
        The table named '{table}' contains {description}.

        Columns:
        {", ".join(column_info)}.

        Relationships:{relationship}.

        This table is useful for analytics such as joins, aggregations, filtering, and trend analysis.
        """

        schema_data.append({
            "table": table,
            "text": schema_text
        })

    return schema_data

def schema_overview():
    """Tables with their columns and row counts, plus the query limits, for the
    frontend's schema panel.

    Row counts go through run_query, so they use the same read-only user and limits
    as every other query."""

    inspector = inspect(engine)
    tables = []

    for table in sorted(inspector.get_table_names()):
        quoted = '"' + table.replace('"', '""') + '"'
        count = run_query(f"SELECT COUNT(*) FROM {quoted}")

        tables.append({
            "name": table,
            "description": table_description(table) or None,
            "columns": [
                {"name": col["name"], "type": str(col["type"])}
                for col in inspector.get_columns(table)
            ],
            "rows": None if "error" in count else count["rows"][0][0],
        })

    return {
        "tables": tables,
        "limits": {"timeout_ms": QUERY_TIMEOUT_MS, "max_rows": QUERY_MAX_ROWS},
    }
