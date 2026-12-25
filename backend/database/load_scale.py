r"""Step 13: build the scale-test database olist_scale (Olist plus decoy tables).

Run it from the backend folder. Like load_olist.py it needs the postgres
(admin) password, which is not saved anywhere:
    .\venv\Scripts\python.exe -m database.load_scale --data D:\olist
Add --check to read every file and prepare every row without connecting.

The CHESS paper tests large schemas by merging several databases into one
(Section 4.1.1). This does the same on a small scale:
1. the 11 Olist tables, loaded exactly as load_olist.py loads them;
2. 26 decoy tables with 148 columns from two public sample databases
   (scale/decoys.sql): music_* from Chinook, an online music store, and dvd_*
   from Sakila, a DVD rental shop, copied from their SQLite files in
   --data\decoys; then the links between them (scale/decoy_keys.sql).
That makes 37 tables and 218 columns, about three times the olist schema.
None of the 80 questions needs a decoy table, so every gold answer stays the
same. The olist database is not touched: the scale runs choose the new one
with DB_NAME=olist_scale. Everything after CREATE DATABASE is one
transaction: if anything fails, nothing is kept.
"""
import argparse
import csv
import getpass
import io
import re
import sqlite3
import sys
import time
from pathlib import Path

import psycopg2
from psycopg2 import sql

from database.load_olist import BATCH, FILES, PROTECTED, READONLY_ROLE, SCHEMA_FILE, copy_csv

HERE = Path(__file__).resolve().parent
DECOY_SQL = HERE / "scale" / "decoys.sql"
DECOY_KEYS = HERE / "scale" / "decoy_keys.sql"
# (table prefix, SQLite file inside --data)
DECOYS = [
    ("music_", "decoys/chinook/Chinook_Sqlite.sqlite"),
    ("dvd_", "decoys/sakila/sakila_master.db"),
]
NOT_HERE = {"olist"}  # the main database is never rebuilt by this script


def snake(name):
    """InvoiceLineId -> invoice_line_id (Chinook's names; Sakila's are already snake_case)."""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower()


def decoy_tables():
    """[(table, [columns])] in decoys.sql order, read from its CREATE TABLE blocks."""
    tables = []
    for m in re.finditer(r"CREATE TABLE (\w+) \((.*?)\n\);", DECOY_SQL.read_text(encoding="utf-8"), re.S):
        lines = [line.strip() for line in m.group(2).strip().splitlines()]
        tables.append((m.group(1), [line.split()[0] for line in lines if not line.startswith("PRIMARY KEY")]))
    return tables


def source_rows(data, table, columns):
    """The rows of one decoy table, read from its SQLite file (read only), in the table's column order."""
    prefix, file = next((p, f) for p, f in DECOYS if table.startswith(p))
    con = sqlite3.connect(f"file:{(Path(data) / file).as_posix()}?mode=ro", uri=True)
    try:
        sources = {snake(n): n for (n,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        source = sources[table[len(prefix):]]
        names = {snake(c[1]): c[1] for c in con.execute(f'PRAGMA table_info("{source}")')}
        missing = [c for c in columns if c not in names]
        if missing:
            raise RuntimeError(f"{table}: {file} has no column(s) {missing}")
        rows = con.execute(f'SELECT {", ".join(chr(34) + names[c] + chr(34) for c in columns)} FROM "{source}"').fetchall()
    finally:
        con.close()
    if any(isinstance(v, bytes) for row in rows for v in row):
        raise RuntimeError(f"{table}: binary data found; it should have been left out")
    return rows


def csv_batches(rows):
    """CSV text for COPY, BATCH rows at a time. A missing value (None) is left
    unquoted, which COPY stores as NULL; every other value is quoted, so an
    empty string stays an empty string."""
    for start in range(0, len(rows), BATCH):
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_NOTNULL).writerows(rows[start:start + BATCH])
        buf.seek(0)
        yield buf


def main():
    parser = argparse.ArgumentParser(description="Build olist_scale: Olist plus decoy tables (Step 13).")
    parser.add_argument("--data", required=True, help=r"folder with ecommerce\, funnel\ and decoys\, e.g. D:\olist")
    parser.add_argument("--dbname", default="olist_scale")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=5432)
    parser.add_argument("--admin-user", default="postgres")
    parser.add_argument("--check", action="store_true", help="read and prepare everything, connect to nothing")
    args = parser.parse_args()

    if args.dbname in PROTECTED | NOT_HERE:
        sys.exit(f"Refusing to load into '{args.dbname}'. Choose a new database name, e.g. olist_scale.")

    paths = {table: Path(args.data) / folder / name for table, folder, name in FILES}
    files = list(paths.values()) + [Path(args.data) / f for _, f in DECOYS]
    missing = [str(p) for p in files if not p.is_file()]
    if missing:
        sys.exit("Missing files:\n  " + "\n  ".join(missing))

    decoys = [(table, columns, source_rows(args.data, table, columns)) for table, columns in decoy_tables()]
    n_columns = sum(len(c) for _, c, _ in decoys)
    print(f"Decoy tables ready: {len(decoys)} tables, {n_columns} columns, "
          f"{sum(len(r) for _, _, r in decoys):,} rows.")
    if args.check:
        for table, columns, rows in decoys:
            sum(1 for _ in csv_batches(rows))  # every row must convert
            print(f"  {table:<24}{len(columns):>4} columns{len(rows):>8,} rows")
        print("Check only: nothing was loaded.")
        return

    password = getpass.getpass(f"Password for Postgres user '{args.admin_user}': ")
    login = dict(host=args.host, port=args.port, user=args.admin_user, password=password)
    start = time.time()

    admin = psycopg2.connect(dbname="postgres", **login)
    admin.autocommit = True  # CREATE DATABASE cannot run inside a transaction
    with admin.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (args.dbname,))
        if cur.fetchone():
            print(f"Database '{args.dbname}' already exists: its tables will be rebuilt.")
        else:
            cur.execute(sql.SQL("CREATE DATABASE {} WITH ENCODING 'UTF8' TEMPLATE template0").format(
                sql.Identifier(args.dbname)))
            print(f"Created database '{args.dbname}'.")
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (READONLY_ROLE,))
        has_readonly_role = cur.fetchone() is not None
    admin.close()

    conn = psycopg2.connect(dbname=args.dbname, **login)
    conn.set_client_encoding("UTF8")
    try:
        with conn.cursor() as cur:
            cur.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
            cur.execute(DECOY_SQL.read_text(encoding="utf-8"))
            print(f"Created 11 Olist tables and {len(decoys)} decoy tables.\n")

            print(f"{'table':<28}{'rows':>11}{'seconds':>9}")
            for table, _, _ in FILES:
                t0 = time.time()
                rows = copy_csv(cur, conn, table, paths[table])
                print(f"{table:<28}{rows:>11,}{time.time() - t0:>9.1f}")
            for table, columns, rows in decoys:
                t0 = time.time()
                copy_sql = sql.SQL("COPY {} ({}) FROM STDIN WITH (FORMAT csv)").format(
                    sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, columns))).as_string(conn)
                for buf in csv_batches(rows):
                    cur.copy_expert(copy_sql, buf)
                print(f"{table:<28}{len(rows):>11,}{time.time() - t0:>9.1f}")

            cur.execute(DECOY_KEYS.read_text(encoding="utf-8"))
            print("\nLinked the decoy tables (their foreign keys all check out).")

            if has_readonly_role:
                role = sql.Identifier(READONLY_ROLE)
                cur.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(args.dbname), role))
                cur.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(role))
                cur.execute(sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}").format(role))
                print(f"'{READONLY_ROLE}' can now read all {11 + len(decoys)} tables (read only).")
            else:
                print(f"WARNING: role '{READONLY_ROLE}' not found, so no access was granted.")

            cur.execute("ANALYZE")
            cur.execute("SELECT COUNT(DISTINCT table_name), COUNT(*) FROM information_schema.columns "
                        "WHERE table_schema = 'public'")
            n_tables, n_cols = cur.fetchone()
        conn.commit()
    except Exception:
        conn.rollback()
        print("\nFAILED: nothing was saved. The error is below.")
        raise
    finally:
        conn.close()

    print(f"\n'{args.dbname}' now has {n_tables} tables and {n_cols} columns. Done in {time.time() - start:.0f} s.")


if __name__ == "__main__":
    main()
