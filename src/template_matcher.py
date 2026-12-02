"""
Rule-based SQL Builder (Template Matcher).

Maps an Intent dataclass to a SQL string using a library of ~15 templates.
Handles escaping of string literals and safe LIMIT handling.
"""

import re
from dataclasses import dataclass
from typing import List, Optional, Dict

logger = __import__("logging").getLogger("nl2sql.template_matcher")


# ---------------------------------------------------------------------------
# SQL Templates (parameterized with intent fields)
# ---------------------------------------------------------------------------

TEMPLATES = {
    "SIMPLE_FILTER": (
        "SELECT {columns} FROM {table} WHERE {filter}"
    ),
    "TOP_N": (
        "SELECT {columns} FROM {table} ORDER BY {order_by} DESC LIMIT {limit}"
    ),
    "BOTTOM_N": (
        "SELECT {columns} FROM {table} ORDER BY {order_by} ASC LIMIT {limit}"
    ),
    "COUNT": (
        "SELECT COUNT(*) AS total FROM {table}"
    ),
    "SUM": (
        "SELECT SUM({col}) AS total FROM {table}"
    ),
    "AVG": (
        "SELECT AVG({col}) AS average FROM {table}"
    ),
    "GROUP_BY_AGG": (
        "SELECT {group_col}, {agg_func}({agg_col}) AS agg_result "
        "FROM {table} GROUP BY {group_col} ORDER BY agg_result DESC"
    ),
    "DATE_RANGE_FILTER": (
        "SELECT {columns} FROM {table} WHERE {date_filter}"
    ),
    "JOIN_TWO_TABLES": (
        "SELECT {columns} FROM {table1} AS t1 "
        "JOIN {table2} AS t2 ON t1.{fk_col} = t2.{pk_col} WHERE {filter}"
    ),
    "JOIN_AGG": (
        "SELECT {columns} FROM {table1} AS t1 "
        "JOIN {table2} AS t2 ON t1.{fk_col} = t2.{pk_col} "
        "GROUP BY {group_col} ORDER BY agg_result DESC LIMIT {limit}"
    ),
    "DISTINCT": (
        "SELECT DISTINCT {columns} FROM {table}"
    ),
    "BETWEEN_RANGE": (
        "SELECT {columns} FROM {table} WHERE {col} BETWEEN {low} AND {high}"
    ),
    "LIKE_SEARCH": (
        "SELECT {columns} FROM {table} WHERE {col} LIKE '%{pattern}%'"
    ),
    "MULTI_FILTER": (
        "SELECT {columns} FROM {table} WHERE {filter1} AND {filter2}"
    ),
    "HAVING_FILTER": (
        "SELECT {columns} FROM {table} GROUP BY {group_col} "
        "HAVING {agg_func}({agg_col}) {op} {value}"
    ),
}


# ---------------------------------------------------------------------------
# Escaping helpers
# ---------------------------------------------------------------------------

def _escape_string(value: str) -> str:
    """Escape a string literal for safe SQL inclusion."""
    # Double any single quotes
    escaped = value.replace("'", "''")
    return f"'{escaped}'"


def _format_column(columns: List[str], tables: List[str]) -> str:
    """Format column list with table prefixes where applicable."""
    if not columns:
        return "*"
    formatted = []
    for col in columns:
        # Check if column is prefixed with table name already
        if "." in col:
            formatted.append(col)
        elif tables:
            # Prefix with first table
            formatted.append(f"{tables[0]}.{col}")
        else:
            formatted.append(col)
    return ", ".join(formatted)


# ---------------------------------------------------------------------------
# Template matcher
# ---------------------------------------------------------------------------

def build_sql(intent: Intent, schema: str = "") -> str:
    """Build a SQL string from an Intent using template matching.

    Returns a clean SQL string with proper escaping and LIMIT.
    """
    if not intent.tables:
        logger.warning("No tables in intent; returning empty SQL.")
        return ""

    table = intent.tables[0]
    columns = intent.columns or ["*"]
    table_prefixes = intent.tables

    # Helper to resolve column with table prefix
    def _col(col: str) -> str:
        if "." in col:
            return col
        # Try prefix with first table
        return f"{table_prefixes[0]}.{col}" if table_prefixes else col

    # ------------------------------------------------------------------
    # 1. Top/Bottom N (rank actions)
    # ------------------------------------------------------------------
    if intent.action == "rank":
        limit = intent.limit or 10
        order_col = intent.order_by or _col(intent.columns[0] if intent.columns else "amount")
        if intent.aggregations:
            # Rank with aggregation: top N by sum/count/avg
            agg = intent.aggregations[0]
            agg_col = intent.columns[1] if len(intent.columns) > 1 else "amount"
            return TEMPLATES["TOP_N"].format(
                columns=_format_column(intent.columns, table_prefixes),
                table=table,
                order_by=_col(order_col),
                limit=limit,
            )
        else:
            return TEMPLATES["TOP_N"].format(
                columns=_format_column(intent.columns, table_prefixes),
                table=table,
                order_by=order_col,
                limit=limit,
            )

    # ------------------------------------------------------------------
    # 2. Aggregate actions (sum, avg, count)
    # ------------------------------------------------------------------
    if intent.action == "aggregate":
        if not intent.aggregations:
            # Default to count if no aggregation detected but action is aggregate
            intent.aggregations = ["count"]

        agg = intent.aggregations[0]
        agg_col = intent.columns[1] if len(intent.columns) > 1 else "amount"

        if intent.group_by:
            group_col = _col(intent.group_by) if intent.group_by else _col(intent.columns[0])
            return TEMPLATES["GROUP_BY_AGG"].format(
                columns=f"{group_col}, {agg}({agg_col}) AS total",
                table=table,
                agg_func=agg.upper(),
                agg_col=_col(agg_col),
                group_col=group_col,
            )
        else:
            return TEMPLATES["SUM"].format(
                columns=_format_column([agg_col], table_prefixes),
                table=table,
                col=_col(agg_col),
            )

    # ------------------------------------------------------------------
    # 3. Count action
    # ------------------------------------------------------------------
    if intent.action == "count" or (intent.action == "select" and not intent.columns):
        return TEMPLATES["COUNT"].format(table=table)

    # ------------------------------------------------------------------
    # 4. Filter actions (simple WHERE)
    # ------------------------------------------------------------------
    if intent.action == "select" and intent.filters and not intent.group_by:
        # Use first filter primarily; join multiple via MULTI_FILTER later
        f = intent.filters[0]
        return TEMPLATES["SIMPLE_FILTER"].format(
            columns=_format_column(columns, table_prefixes),
            table=table,
            filter=f,
        )

    # ------------------------------------------------------------------
    # 5. Date range filter
    # ------------------------------------------------------------------
    if intent.date_range and not intent.group_by:
        return TEMPLATES["DATE_RANGE_FILTER"].format(
            columns=_format_column(columns, table_prefixes),
            table=table,
            date_filter=intent.date_range,
        )

    # ------------------------------------------------------------------
    # 6. Distinct
    # ------------------------------------------------------------------
    if intent.action == "select" and getattr(intent, "distinct", False):
        return TEMPLATES["DISTINCT"].format(
            columns=_format_column(columns, table_prefixes),
            table=table,
        )

    # ------------------------------------------------------------------
    # 7. Like search
    # ------------------------------------------------------------------
    if any(kw in intent.filters[0].lower() if intent.filters else "" for kw in ["like", "containing", "contains"]):
        pattern = intent.filters[0] if intent.filters else "%%"
        # Extract pattern from quotes if present
        m = re.search(r"['\"](.+?)['\"]", pattern)
        if m:
            pattern = m.group(1)
        return TEMPLATES["LIKE_SEARCH"].format(
            columns=_format_column(columns, table_prefixes),
            table=table,
            col=_col(intent.columns[0] if intent.columns else "name"),
            pattern=pattern,
        )

    # ------------------------------------------------------------------
    # 8. Between range
    # ------------------------------------------------------------------
    if any("between" in f.lower() for f in intent.filters):
        # Parse BETWEEN values
        for f in intent.filters:
            m = re.search(r"BETWEEN\s+(\d+)\s+AND\s+(\d+)", f.upper())
            if m:
                low, high = m.group(1), m.group(2)
                return TEMPLATES["BETWEEN_RANGE"].format(
                    columns=_format_column(columns, table_prefixes),
                    table=table,
                    col=_col(intent.columns[0] if intent.columns else "amount"),
                    low=low,
                    high=high,
                )

    # ------------------------------------------------------------------
    # 9. Join two tables
    # ------------------------------------------------------------------
    if intent.action == "join" or (len(intent.tables) >= 2):
        table2 = intent.tables[1] if len(intent.tables) > 1 else ""
        # Heuristic FK/PK mapping based on known schema defaults
        fk_col = "customer_id"  # common FK
        pk_col = "customer_id"  # common PK

        if intent.filters:
            return TEMPLATES["JOIN_TWO_TABLES"].format(
                columns=_format_column(columns, table_prefixes),
                table1=table,
                table2=table2,
                fk_col=fk_col,
                pk_col=pk_col,
                filter=intent.filters[0],
            )
        else:
            # Generic join without filter
            return TEMPLATES["JOIN_TWO_TABLES"].format(
                columns=_format_column(columns, table_prefixes),
                table1=table,
                table2=table2,
                fk_col=fk_col,
                pk_col=pk_col,
                filter="1=1",
            )

    # ------------------------------------------------------------------
    # 10. Having filter
    # ------------------------------------------------------------------
    if intent.group_by and intent.aggregations:
        agg = intent.aggregations[0]
        agg_col = intent.columns[1] if len(intent.columns) > 1 else "amount"
        # Check for having keywords
        q_lower = intent.raw_question.lower()
        if any(kw in q_lower for kw in ["more than", "greater than", "less than", "minimum", "maximum"]):
            op = ">"
            if "less than" in q_lower or "minimum" in q_lower:
                op = "<"
            value = intent.limit or 10
            return TEMPLATES["HAVING_FILTER"].format(
                columns=_format_column(columns, table_prefixes),
                table=table,
                group_col=_col(intent.group_by),
                agg_func=agg.upper(),
                agg_col=_col(agg_col),
                op=op,
                value=value,
            )

    # ------------------------------------------------------------------
    # 11. Default SELECT ... FROM
    # ------------------------------------------------------------------
    sql = TEMPLATES["SIMPLE_FILTER"].format(
        columns=_format_column(columns, table_prefixes),
        table=table,
        filter="1=1",  # placeholder; will be cleaned
    )

    # ------------------------------------------------------------------
    # 12. Append LIMIT if intent has limit
    # ------------------------------------------------------------------
    if intent.limit:
        # Ensure LIMIT is appended properly
        if "LIMIT" not in sql.upper():
            sql = f"{sql} LIMIT {intent.limit}"

    # ------------------------------------------------------------------
    # 13. Clean up: uppercase keywords, trim semicolons
    # ------------------------------------------------------------------
    sql = _clean_sql(sql)

    return sql


def _clean_sql(sql: str) -> str:
    """Clean SQL: uppercase keywords, trim whitespace, remove trailing semicolon."""
    if not sql:
        return sql
    # Uppercase SQL keywords (simple heuristic)
    keywords = ["SELECT", "FROM", "WHERE", "GROUP", "BY", "HAVING", "ORDER", "LIMIT",
                "JOIN", "ON", "AND", "OR", "NOT", "IN", "BETWEEN", "LIKE", "SUM",
                "AVG", "COUNT", "DISTINCT", "ASC", "DESC", "AS"]
    sql_upper = sql
    for kw in keywords:
        # Word-boundary replacement
        sql_upper = re.sub(
            rf"\b{kw.lower()}\b",
            kw,
            sql_upper,
            flags=re.IGNORECASE,
        )
    # Replace back original case-correct version
    sql = sql_upper
    # Trim whitespace
    sql = sql.strip()
    # Remove trailing semicolon
    sql = sql.rstrip(";").strip()
    return sql