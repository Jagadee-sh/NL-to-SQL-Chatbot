"""
Rule-based SQL Explanation.

Reads a SQL query and produces plain English explanation.

No LLM needed — pure regex/parsing.

Output format:
"This query selects [columns] from [table], filters by [condition],
groups by [column], orders by [column] descending, returns [limit] rows."
"""

import re
from typing import List, Optional


def explain_sql(sql: str) -> str:
    """Explain a SQL query in plain English.

    Returns a human-readable description of the query.
    """
    if not sql or not sql.strip():
        return "Empty SQL query provided."

    sql = sql.strip()
    result_parts: List[str] = []

    # Normalize: remove trailing semicolons, extra whitespace
    sql_clean = re.sub(r";\s*$", "", sql).strip()

    # --- Detect SELECT/WITH ---
    is_select = bool(re.search(r"^\s*SELECT\b", sql_clean, re.IGNORECASE))
    is_with = bool(re.search(r"^\s*WITH\b", sql_clean, re.IGNORECASE))

    if not is_select and not is_with:
        return f"This query is not a SELECT (or WITH) statement."

    # --- Extract columns ---
    # Handle: SELECT col1, col2, ... FROM ...
    # Also handle: SELECT * FROM ...
    col_match = re.search(
        r"SELECT\s+(.+?)\s+FROM\b", sql_clean, re.IGNORECASE | re.DOTALL
    )
    if col_match:
        cols_raw = col_match.group(1)
        # Split by comma but be careful with expressions
        cols = [c.strip() for c in cols_raw.split(",")]
        # Simplify: take first non-* column description
        if cols and cols[0].lower() != "*":
            col_desc = ", ".join(cols[:3])
            if len(cols) > 3:
                col_desc += f" +{len(cols)-3} more"
        else:
            col_desc = "all columns"
    else:
        col_desc = "all columns"

    result_parts.append(f"selects {col_desc}")

    # --- Extract table ---
    from_match = re.search(r"\bFROM\s+(\w+)(?:\s+AS\s+\w+)?", sql_clean, re.IGNORECASE)
    if from_match:
        table = from_match.group(1)
        result_parts.append(f"from {table}")
    else:
        result_parts.append("from [table]")

    # --- Extract WHERE condition ---
    where_match = re.search(r"\bWHERE\s+(.+?)(?:\s+GROUP\s+BY|\s+ORDER\s+BY|\s+HAVING|\s+LIMIT|$)",
                           sql_clean, re.IGNORECASE | re.DOTALL)
    if where_match:
        where_clause = where_match.group(1).strip()
        # Truncate if very long
        if len(where_clause) > 80:
            where_clause = where_clause[:80] + "..."
        result_parts.append(f"filters by {where_clause}")
    else:
        result_parts.append("no filters")

    # --- Extract GROUP BY ---
    group_match = re.search(
        r"\bGROUP\s+BY\s+(\w+)(?:\s+ASC|\s+DESC)?",
        sql_clean, re.IGNORECASE
    )
    if group_match:
        result_parts.append(f"groups by {group_match.group(1)}")
    else:
        result_parts.append("no grouping")

    # --- Extract ORDER BY ---
    order_match = re.search(
        r"\bORDER\s+BY\s+(\w+)(?:\s+ASC|\s+DESC)?",
        sql_clean, re.IGNORECASE
    )
    if order_match:
        direction = order_match.group(2) or "ascending"
        result_parts.append(f"orders by {order_match.group(1)} {direction}")
    else:
        result_parts.append("no ordering")

    # --- Extract LIMIT ---
    limit_match = re.search(r"\bLIMIT\s+(\d+)", sql_clean, re.IGNORECASE)
    if limit_match:
        result_parts.append(f"returns {limit_match.group(1)} rows")
    else:
        result_parts.append("returns all rows")

    # --- Build final sentence ---
    sentence = "This query " + ", ".join(result_parts) + "."
    return sentence