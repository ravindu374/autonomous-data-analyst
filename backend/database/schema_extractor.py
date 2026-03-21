from sqlalchemy import inspect
from database.db import engine


TABLE_DESCRIPTIONS = {
    "customers": "stores customer personal and demographic information",
    "orders": "stores customer order transactions",
    "order_items": "stores individual items within each order including quantity and price",
    "products": "contains product details such as name, category, and pricing",
    "payments": "stores payment transactions for each order including method and amount"
}

TABLE_RELATIONSHIPS = {
    "orders": "Each order belongs to a customer via customer_id",
    "order_items": "Each order item belongs to an order via order_id and references a product via product_id",
    "payments": "Each payment is associated with an order via order_id",
    "customers": "Customers can have multiple orders",
    "products": "Products can appear in multiple order items"
}


def extract_schema():

    inspector = inspect(engine)

    schema_data = []

    tables = inspector.get_table_names()

    for table in tables:

        columns = inspector.get_columns(table)

        column_info = []

        for col in columns:
            column_info.append(f"{col['name']} ({col['type']})")

        description = TABLE_DESCRIPTIONS.get(
            table, "contains structured data for business operations"
        )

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