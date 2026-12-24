r"""Load the original Olist CSV files into a new PostgreSQL database.

Run it from the backend folder:
    .\venv\Scripts\python.exe -m database.load_olist --data D:\olist

1. Checks that all 11 CSV files are there.
2. Asks for the postgres (admin) password. It is not saved anywhere.
3. Creates the database "olist" if it does not exist yet.
4. Runs olist/schema.sql: tables, keys, indexes and descriptions.
5. Copies the rows in, parent tables first, so every link can be checked.
6. Lets analyst_readonly read the tables, then updates the statistics
   Postgres uses to plan queries.
Steps 4 to 6 are one transaction: if anything fails, nothing is kept.
"""
import argparse
import csv
import getpass
import io
import sys
import time
from pathlib import Path

import psycopg2
from psycopg2 import sql

SCHEMA_FILE = Path(__file__).resolve().parent / "olist" / "schema.sql"
READONLY_ROLE = "analyst_readonly"
PROTECTED = {"postgres", "template0", "template1"}  # never load into these
BATCH = 50_000  # rows sent to Postgres per COPY

# (table, folder inside --data, file). A table comes after the tables it points to.
FILES = [
    ("category_translation", "ecommerce", "product_category_name_translation.csv"),
    ("customers", "ecommerce", "olist_customers_dataset.csv"),
    ("sellers", "ecommerce", "olist_sellers_dataset.csv"),
    ("products", "ecommerce", "olist_products_dataset.csv"),
    ("orders", "ecommerce", "olist_orders_dataset.csv"),
    ("order_items", "ecommerce", "olist_order_items_dataset.csv"),
    ("payments", "ecommerce", "olist_order_payments_dataset.csv"),
    ("order_reviews", "ecommerce", "olist_order_reviews_dataset.csv"),
    ("geolocation", "ecommerce", "olist_geolocation_dataset.csv"),
    ("marketing_qualified_leads", "funnel", "olist_marketing_qualified_leads_dataset.csv"),
    ("closed_deals", "funnel", "olist_closed_deals_dataset.csv"),
]


def table_columns(cur, table):
    cur.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = %s ORDER BY ordinal_position",
        (table,),
    )
    return [row[0] for row in cur.fetchall()]


def copy_csv(cur, conn, table, path):
    """Send one CSV file to Postgres, BATCH rows at a time. Returns the row count.

    Python's csv module reads the file (it copes with the byte-order mark,
    Windows line endings and line breaks inside quoted comments) and writes
    clean CSV for COPY. An empty field is written without quotes, which COPY
    stores as NULL."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        expected = table_columns(cur, table)
        if header != expected:
            raise RuntimeError(f"{path.name}: columns {header} do not match table {table}: {expected}")

        copy_sql = sql.SQL("COPY {} FROM STDIN WITH (FORMAT csv)").format(sql.Identifier(table)).as_string(conn)
        total = 0
        while True:
            buf = io.StringIO()
            writer = csv.writer(buf, lineterminator="\n")
            n = 0
            for row in reader:
                writer.writerow(row)
                n += 1
                if n == BATCH:
                    break
            if n == 0:
                return total
            buf.seek(0)
            cur.copy_expert(copy_sql, buf)
            total += n


def main():
    parser = argparse.ArgumentParser(description="Load the Olist CSV files into PostgreSQL.")
    parser.add_argument("--data", required=True, help=r"folder that holds ecommerce\ and funnel\, e.g. D:\olist")
    parser.add_argument("--dbname", default="olist")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=5432)
    parser.add_argument("--admin-user", default="postgres")
    args = parser.parse_args()

    if args.dbname in PROTECTED:
        sys.exit(f"Refusing to load into '{args.dbname}'. Choose a new database name.")

    paths = {table: Path(args.data) / folder / name for table, folder, name in FILES}
    missing = [str(p) for p in paths.values() if not p.is_file()]
    if missing:
        sys.exit("Missing files:\n  " + "\n  ".join(missing))

    password = getpass.getpass(f"Password for Postgres user '{args.admin_user}': ")
    login = dict(host=args.host, port=args.port, user=args.admin_user, password=password)
    start = time.time()

    # CREATE DATABASE cannot run inside a transaction, so this connection
    # commits every statement on its own (autocommit).
    admin = psycopg2.connect(dbname="postgres", **login)
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (args.dbname,))
        if cur.fetchone():
            print(f"Database '{args.dbname}' already exists: its 11 tables will be rebuilt.")
        else:
            cur.execute(
                sql.SQL("CREATE DATABASE {} WITH ENCODING 'UTF8' TEMPLATE template0").format(
                    sql.Identifier(args.dbname)
                )
            )
            print(f"Created database '{args.dbname}'.")
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (READONLY_ROLE,))
        has_readonly_role = cur.fetchone() is not None
    admin.close()

    conn = psycopg2.connect(dbname=args.dbname, **login)
    conn.set_client_encoding("UTF8")
    try:
        with conn.cursor() as cur:
            cur.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
            print("Created 11 tables with their keys, indexes and descriptions.\n")

            print(f"{'table':<28}{'rows':>11}{'seconds':>9}")
            for table, _, _ in FILES:
                t0 = time.time()
                rows = copy_csv(cur, conn, table, paths[table])
                print(f"{table:<28}{rows:>11,}{time.time() - t0:>9.1f}")

            if has_readonly_role:
                role = sql.Identifier(READONLY_ROLE)
                cur.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(args.dbname), role))
                cur.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(role))
                cur.execute(sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}").format(role))
                print(f"\n'{READONLY_ROLE}' can now read all 11 tables (read only).")
            else:
                print(f"\nWARNING: role '{READONLY_ROLE}' not found, so no access was granted.")

            cur.execute("ANALYZE")
        conn.commit()
    except Exception:
        conn.rollback()
        print("\nFAILED: nothing was saved. The error is below.")
        raise
    finally:
        conn.close()

    print(f"Done in {time.time() - start:.0f} s.")


if __name__ == "__main__":
    main()
