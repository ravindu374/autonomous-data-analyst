"""Step 9 of the CHESS upgrade: the schema selector.

The paper's selector narrows the schema in three model calls: it filters
columns one by one with a cheap model, then picks tables, then picks
columns, each time reasoning first and answering in JSON. This keeps the
idea on a small budget:

1. Free filter, no model: keep the columns the keyword search found
   (Step 6), the columns a value hint points to (Step 8), the tables on the
   join paths between them, and the keys of every kept table.
2. One llama3 call: shown that smaller schema, with descriptions, value
   hints and join conditions, it reasons and then names the tables and
   columns the SQL needs.
3. Repair, no model: drop names that are not in the shown schema, add the
   tables on the join paths between the chosen tables and the key columns
   those joins use. If the answer cannot be used, the free filter's schema
   is kept.
"""
from database.schema_extractor import TABLE_DESCRIPTIONS
from services.chess.column_index import search_keywords
from services.chess.schema_graph import table_of
from services.chess.value_match import format_hint

KEYWORD_K = 5  # columns per keyword (Step 6)


def free_filter(question, keywords, hints, graph, k=KEYWORD_K):
    """Tables and columns kept without a model call."""
    found = {h["id"] for h in search_keywords(question, keywords, k=k)}
    columns = found | {f"{h['table']}.{h['column']}" for h in hints}
    tables = graph.join_tables({table_of(c) for c in columns})
    columns |= graph.table_keys(tables) | graph.join_keys(tables)
    return tables, columns


def all_columns(graph):
    """Every table and column, for the Step 12 ablations that skip the filter."""
    tables = set(graph.columns)
    return tables, {f"{t}.{c}" for t in tables for c in graph.columns[t]}


def describe_column(cid, graph, hints_by_column, descriptions=True):
    c = graph.info[cid]
    notes = [c["type"]]
    if c["primary_key"]:
        notes.append("primary key")
    if c["references"]:
        notes.append(f"links to {c['references']}")
    line = f"  - {cid} ({', '.join(notes)})" + (f": {c['description']}" if descriptions else "")
    if cid in hints_by_column:
        line += " Stored values like words in the question: " + ", ".join(f"'{v}'" for v in hints_by_column[cid])
    return line


def schema_text(tables, columns, graph, hints, descriptions=True):
    """The schema as the model sees it: tables, columns, value hints, joins.

    descriptions=False leaves out the column descriptions (a Step 12 ablation).
    """
    hints_by_column = {}
    for h in hints:
        cid = f"{h['table']}.{h['column']}"
        if cid in columns:
            hints_by_column.setdefault(cid, []).append(h["value"])
    lines = []
    for table in sorted(tables):
        lines.append(f"Table {table}: {TABLE_DESCRIPTIONS.get(table, '')}")
        for column in graph.columns[table]:  # database order
            cid = f"{table}.{column}"
            if cid in columns:
                lines.append(describe_column(cid, graph, hints_by_column, descriptions))
    joins = graph.joins(tables)
    if joins:
        lines.append("How the tables join:")
        lines += [f"  {j}" for j in joins]
    return "\n".join(lines)


PROMPT = """You are choosing the parts of a PostgreSQL database needed to answer a question with one SQL query.

Database (only the parts that may matter):
<<SCHEMA>>

Question: <<QUESTION>>

Think about what the question asks for, which tables hold that information, how they join, and which
columns the query must use to filter, group, count, sort or show the answer.

Choose as few tables as possible: a table is needed only if the query reads a column from it, or must
pass through it to join two needed tables. An unneeded table makes the query join it, which can drop
or repeat rows. "Stored values like words in the question" are real values from the database; they
point to a column only when that column is what the question means.

Answer with JSON only, reasoning first:
{"reasoning": "<two or three sentences>", "tables": ["table", ...], "columns": ["table.column", ...]}
List every column the query uses, including the columns used to join the chosen tables."""


def build_prompt(question, tables, columns, graph, hints, descriptions=True):
    schema = schema_text(tables, columns, graph, hints, descriptions)
    return PROMPT.replace("<<SCHEMA>>", schema).replace("<<QUESTION>>", question)


def repair(answer, shown_tables, shown_columns, graph):
    """The model's choice, cleaned and completed; None if nothing usable was named."""
    if not isinstance(answer, dict):
        return None
    named_tables = {t for t in answer.get("tables") or [] if isinstance(t, str) and t in shown_tables}
    named_columns = {c for c in answer.get("columns") or [] if isinstance(c, str) and c in shown_columns}
    if not named_columns:
        return None
    tables = graph.join_tables(named_tables | {table_of(c) for c in named_columns})
    columns = named_columns | graph.join_keys(tables)
    return tables, columns


def select_schema(question, keywords, hints, graph, ask_json, shown=None, use_model=True, descriptions=True):
    """Run all three stages. ask_json(prompt) -> (parsed answer, raw text).

    Step 12 ablations: shown replaces the free filter's (tables, columns), e.g.
    with all_columns(graph); use_model=False skips the llama3 call and keeps
    everything shown; descriptions=False leaves column descriptions out.
    """
    shown_tables, shown_columns = shown or free_filter(question, keywords, hints, graph)
    if use_model:
        prompt = build_prompt(question, shown_tables, shown_columns, graph, hints, descriptions)
        answer, raw = ask_json(prompt)
        repaired = repair(answer, shown_tables, shown_columns, graph)
    else:
        prompt, answer, raw, repaired = "", None, "", (shown_tables, shown_columns)
    fallback = repaired is None
    tables, columns = (shown_tables, shown_columns) if fallback else repaired
    kept_hints = [h for h in hints if f"{h['table']}.{h['column']}" in columns]
    return {
        "free_filter": {"tables": sorted(shown_tables), "columns": sorted(shown_columns)},
        "tables": sorted(tables), "columns": sorted(columns),
        "hints": [format_hint(h) for h in kept_hints],
        "reasoning": (answer or {}).get("reasoning", "") if isinstance(answer, dict) else "",
        "fallback": fallback, "prompt_chars": len(prompt), "raw": raw,
    }
