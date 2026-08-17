import re

BLOCKED_KEYWORDS = [
    "delete", "drop", "truncate", "alter", "update", "insert",
    "grant", "revoke", "create", "replace", "merge", "rename",
    "vacuum", "reindex", "call",
]

REJECTION_PREFIX = "BLOCKED:"

_READ_ONLY_START = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)
_BLOCKED_PATTERN = re.compile(r"\b(" + "|".join(BLOCKED_KEYWORDS) + r")\b", re.IGNORECASE)


def check_read_only(sql: str):
    """Returns None if sql is a safe read-only SELECT, otherwise a rejection message."""

    cleaned = (sql or "").strip().rstrip(";").strip()

    if not cleaned:
        return f"{REJECTION_PREFIX} Empty query."

    if ";" in cleaned:
        return f"{REJECTION_PREFIX} Multiple statements are not allowed."

    if not _READ_ONLY_START.match(cleaned):
        return f"{REJECTION_PREFIX} Only SELECT queries are allowed."

    match = _BLOCKED_PATTERN.search(cleaned)
    if match:
        return (
            f"{REJECTION_PREFIX} '{match.group(1).upper()}' is not allowed. "
            "Only read-only SELECT queries can be run."
        )

    return None
