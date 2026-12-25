"""Step 11 of the CHESS upgrade: pick one query from several by their results.

Several candidate queries are written for the same question. Queries that
return the same rows are taken to be the same answer, and the answer most
candidates agree on wins (self-consistency, voting on execution results).

The paper's code does this in aggregate_sqls (src/database_utils/execution.py):
- every candidate is run; a query that fails gets no vote;
- the rest are grouped by the set of rows they return;
- the biggest group wins, and a tie goes to the group seen first;
- the shortest SQL in the winning group is returned;
- if every query failed, the first one is returned.
Changes here:
- all returned rows are compared (the paper compares the first 30);
- numbers are compared to 2 decimal places and the order of the columns is
  ignored, so the same answer written two ways counts as agreement;
- a group that returned rows beats a group that returned none, as in the
  writer (Step 10), where "no rows" is a problem to fix.
Candidate 1 is the temperature-0 query, so when every candidate disagrees,
the answer is the one Step 10 would have given.
"""
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")


def _value(value):
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float, Decimal)):
        try:
            return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)
        except InvalidOperation:  # NaN or infinity
            return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def result_key(result):
    """What a result says, in a form that compares equal for equal answers.

    None for a failed query; an empty frozenset for no rows.
    """
    if "error" in result:
        return None
    rows = [tuple(_value(v) for v in row) for row in result.get("rows") or []]
    if not rows:
        return frozenset()
    # Put the columns in an order that depends only on what they hold.
    order = sorted(range(len(rows[0])), key=lambda j: sorted(repr(row[j]) for row in rows))
    return frozenset(tuple(row[j] for j in order) for row in rows)


def vote(candidates):
    """Choose among candidates, each a dict with "sql" and "result", candidate 1 first.

    Returns {"winner": index, "groups": [[indexes], ...], "group_of": [group or None, ...]}.
    Groups are numbered in the order they were first seen; a failed query has no group.
    """
    answers = [result_key(c["result"]) for c in candidates]
    groups = {}
    for i, key in enumerate(answers):
        if key is not None:
            groups.setdefault(key, []).append(i)
    keys = list(groups)
    group_of = [keys.index(k) if k is not None else None for k in answers]
    if not groups:
        return {"winner": 0, "groups": [], "group_of": group_of}
    # max() keeps the first of equals, so a tie goes to the group seen first.
    best = max(keys, key=lambda k: (bool(k), len(groups[k])))
    winner = min(groups[best], key=lambda i: len(candidates[i]["sql"] or ""))
    return {"winner": winner, "groups": [groups[k] for k in keys], "group_of": group_of}
