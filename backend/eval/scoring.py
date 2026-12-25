"""How one answer is scored. Pure functions: no database and no model.

The main score is execution accuracy, as in the BIRD benchmark: the app's
SQL is correct if it returns the same set of rows as the gold SQL. Two
small allowances make the comparison about the answer, not its wording:
- columns may come in any order;
- numbers are rounded to 2 decimals, and numbers written as text count
  as numbers, so 4.0864, 4.09 and '4.09' all match.

The relaxed score also accepts extra columns, as long as the gold columns
are all there.
"""
import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from itertools import product

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.qualify import qualify

CENT = Decimal("0.01")
MAX_COLUMN_MATCHES = 10_000  # how many column pairings to try before giving up
_NUMBER_TEXT = re.compile(r"^-?\d+(\.\d+)?$")
# Text in SQL that is a date, a number or a time span, not a value like 'credit_card'.
_NOT_A_VALUE = re.compile(r"^(\d{4}-\d{2}(-\d{2})?.*|-?\d+(\.\d+)?|\d+\s+\w+)$")


def normalize(value):
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (int, float, Decimal)) or _NUMBER_TEXT.match(str(value).strip()):
        try:
            return Decimal(str(value).strip()).quantize(CENT, rounding=ROUND_HALF_UP)
        except InvalidOperation:  # NaN or infinity
            return str(value)
    return str(value)


def normalize_rows(rows):
    return [tuple(normalize(v) for v in row) for row in rows]


def rows_match(gold_rows, pred_rows, allow_extra_columns=False):
    """True if pred_rows hold the same set of rows as gold_rows.

    Columns are matched by their values, so their order does not matter.
    With allow_extra_columns, pred_rows may have more columns than gold_rows.
    """
    gold = set(normalize_rows(gold_rows))
    pred = normalize_rows(pred_rows)
    if not gold or not pred:
        return not gold and not pred

    gold_width, pred_width = len(next(iter(gold))), len(pred[0])
    if pred_width < gold_width or (pred_width > gold_width and not allow_extra_columns):
        return False

    # A gold column can only pair with a pred column holding the same values.
    gold_values = [{row[j] for row in gold} for j in range(gold_width)]
    pred_values = [{row[k] for row in pred} for k in range(pred_width)]
    candidates = [[k for k in range(pred_width) if pred_values[k] == gold_values[j]] for j in range(gold_width)]

    for tried, columns in enumerate(product(*candidates)):
        if tried >= MAX_COLUMN_MATCHES:
            break
        if len(set(columns)) == gold_width and {tuple(row[k] for k in columns) for row in pred} == gold:
            return True
    return False


def _parse(sql):
    try:
        return sqlglot.parse_one(sql, read="postgres")
    except Exception:
        return None


def tables_used(sql):
    """The real tables a query reads, or None if the SQL cannot be read."""
    tree = _parse(sql or "")
    if tree is None:
        return None
    ctes = {c.alias_or_name for c in tree.find_all(exp.CTE)}
    return sorted({t.name for t in tree.find_all(exp.Table)} - ctes)


def columns_used(sql, schema):
    """'table.column' for every real column a query uses.

    schema maps each table to its columns, {table: {column: type}}; it lets
    sqlglot work out which table an unqualified column belongs to.
    """
    tree = qualify(_parse(sql), schema=schema, dialect="postgres", validate_qualify_columns=False)
    alias_to_table = {t.alias_or_name: t.name for t in tree.find_all(exp.Table)}
    found = set()
    for col in tree.find_all(exp.Column):
        table = alias_to_table.get(col.table)
        if table in schema and col.name in schema[table]:
            found.add(f"{table}.{col.name}")
    return found


def value_conditions(sql, schema):
    """('table.column', value) for every text value the query compares a text column with.

    Covers col = 'x', col <> 'x', col IN ('x', 'y') and col LIKE 'x', with the
    column alone or inside a function such as LOWER(col).
    """
    tree = qualify(_parse(sql), schema=schema, dialect="postgres", validate_qualify_columns=False)
    alias_to_table = {t.alias_or_name: t.name for t in tree.find_all(exp.Table)}

    def text_column(node):
        col = node if isinstance(node, exp.Column) else node.find(exp.Column)
        if col is None:
            return None
        table = alias_to_table.get(col.table)
        col_type = schema.get(table, {}).get(col.name, "")
        return f"{table}.{col.name}" if any(t in col_type.upper() for t in ("CHAR", "TEXT")) else None

    found = set()
    for node in tree.find_all(exp.EQ, exp.NEQ, exp.Like, exp.ILike):
        for side, other in ((node.left, node.right), (node.right, node.left)):
            if isinstance(other, exp.Literal) and other.is_string and not isinstance(side, exp.Literal):
                column = text_column(side)
                if column:
                    found.add((column, other.this))
    for node in tree.find_all(exp.In):
        column = text_column(node.this)
        if column:
            found |= {(column, e.this) for e in node.expressions if isinstance(e, exp.Literal) and e.is_string}
    return found


def text_values(sql):
    """The text values a query compares with, such as 'credit_card' or 'SP'."""
    tree = _parse(sql or "")
    if tree is None:
        return set()
    return {
        lit.this
        for lit in tree.find_all(exp.Literal)
        if lit.is_string and not _NOT_A_VALUE.match(lit.this.strip())
    }


def error_label(error, gold_sql, pred_sql, retrieved_tables):
    """Why a wrong answer is wrong, as one word. The first rule that fits wins."""
    if error is not None:
        if error.startswith("BLOCKED"):
            return "blocked"
        if re.search(r"column .* does not exist", error):
            return "made_up_column"
        if re.search(r"relation .* does not exist", error):
            return "made_up_table"
        return "sql_error"

    gold_tables = set(tables_used(gold_sql) or [])
    pred_tables = tables_used(pred_sql)
    if not gold_tables <= set(retrieved_tables or []):
        return "table_not_retrieved"
    if pred_tables is not None and not gold_tables <= set(pred_tables):
        return "wrong_table"
    # A wrong value means the app tried a value but not the stored one, e.g.
    # 'credit card' for 'credit_card'. Leaving the filter out is wrong logic.
    gold_values, pred_values = text_values(gold_sql), text_values(pred_sql)
    if not gold_values <= pred_values and pred_values - gold_values:
        return "wrong_value"
    return "wrong_logic"
