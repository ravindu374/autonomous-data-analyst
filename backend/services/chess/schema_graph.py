"""How the Olist tables join, for the schema selector (Step 9) and the SQL writer.

Most joins come from the foreign keys in the database. A few real links
have no foreign key, because the data does not allow one (decided in
Step 1), so they are listed here. Geolocation can be joined to, but never
joined through: it has many rows per zip prefix, so a path through it
multiplies rows (the trap behind q60 and q67 in Baseline C).
"""
from collections import deque
from itertools import combinations

LOGICAL_LINKS = [
    # 13 product categories have no English name, so no foreign key
    ("products.product_category_name", "category_translation.product_category_name"),
    # only 380 of the 842 closed deals match a seller, so no foreign key
    ("closed_deals.seller_id", "sellers.seller_id"),
    ("customers.customer_zip_code_prefix", "geolocation.geolocation_zip_code_prefix"),
    ("sellers.seller_zip_code_prefix", "geolocation.geolocation_zip_code_prefix"),
]
NO_BRIDGE = {"geolocation"}


def table_of(column_id):
    return column_id.split(".")[0]


class SchemaGraph:
    def __init__(self, columns, logical_links=LOGICAL_LINKS):
        self.info = {f"{c['table']}.{c['column']}": c for c in columns}
        self.columns = {}  # table -> {column: type}
        for c in columns:
            self.columns.setdefault(c["table"], {})[c["column"]] = c["type"]
        self.keys = {cid for cid, c in self.info.items() if c["primary_key"] or c["references"]}
        links = [(cid, c["references"]) for cid, c in self.info.items() if c["references"]]
        links += [(a, b) for a, b in logical_links if a in self.info and b in self.info]
        self.links = links
        self.neighbours = {t: set() for t in self.columns}
        for a, b in links:
            self.neighbours[table_of(a)].add(table_of(b))
            self.neighbours[table_of(b)].add(table_of(a))

    def path(self, start, end):
        """Tables on the shortest join path from start to end, or an empty set."""
        previous, todo = {start: None}, deque([start])
        while todo:
            table = todo.popleft()
            if table == end:
                break
            if table in NO_BRIDGE and table != start:
                continue
            for other in sorted(self.neighbours[table]):
                if other not in previous:
                    previous[other] = table
                    todo.append(other)
        if end not in previous:
            return set()
        tables, table = set(), end
        while table is not None:
            tables.add(table)
            table = previous[table]
        return tables

    def join_tables(self, tables):
        """The tables plus every table on the shortest path between two of them."""
        full = set(tables)
        for a, b in combinations(sorted(tables), 2):
            full |= self.path(a, b)
        return full

    def joins(self, tables):
        """'a.x = b.y' for every link between two of the tables."""
        return sorted(f"{a} = {b}" for a, b in self.links if table_of(a) in tables and table_of(b) in tables)

    def join_keys(self, tables):
        """The columns used by the links between the tables."""
        keys = set()
        for a, b in self.links:
            if table_of(a) in tables and table_of(b) in tables:
                keys |= {a, b}
        return keys

    def table_keys(self, tables):
        """Primary and foreign key columns of the tables."""
        return {cid for cid in self.keys if table_of(cid) in tables}
