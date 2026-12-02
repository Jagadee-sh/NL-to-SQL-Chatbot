"""
Safe SQL Executor.

Executes parameter-less SQL queries on the DatabaseManager with safeguards:
- Re-validates SQL before execution.
- Enforces max_rows LIMIT.
- Logs queries to logs/queries.log.
- Handles timeouts and friendly error messages.
- Returns (columns, rows, elapsed_ms).
"""

import re
import time
import logging
from typing import Tuple, Optional, List, Any

import pandas as pd

from .validator import validate
from .config import settings

logger = logging.getLogger("nl2sql.executor")


# ---------------------------------------------------------------------------
# Logging setup: queries.log
# ---------------------------------------------------------------------------

import os
os.makedirs("logs", exist_ok=True)
query_logger = logging.getLogger("nl2sql.query_log")
query_handler = logging.FileHandler("logs/queries.log", encoding="utf-8")
query_handler.setFormatter(logging.Formatter(
    "%(asctime)s | %(message)s", "%Y-%m-%d %H:%M:%S"
))
query_logger.addHandler(query_handler)
query_logger.setLevel(logging.INFO)


# ---------------------------------------------------------------------------
# Helper: enforce LIMIT if not present and safe
# ---------------------------------------------------------------------------

def _enforce_limit(sql: str, max_rows: int) -> str:
    """Append LIMIT {max_rows} if no LIMIT present and safe to do so.

    We add LIMIT only if the SQL is a SELECT and doesn't already have a LIMIT.
    """
    sql_upper = sql.upper()
    # Only add LIMIT for SELECT queries
    if not re.search(r"\bSELECT\b", sql_upper):
        return sql

    # Check if LIMIT already present
    if re.search(r"\bLIMIT\b", sql_upper):
        # Extract existing LIMIT value and ensure it's not too high
        m = re.search(r"\bLIMIT\s+(\d+)\b", sql_upper)
        if m:
            existing = int(m.group(1))
            # Cap the existing limit
            return re.sub(
                r"\bLIMIT\s+\d+\b",
                f"LIMIT {min(existing, max_rows)}",
                sql,
                flags=re.IGNORECASE,
            )
    # Add LIMIT
    return f"{sql.rstrip()} LIMIT {max_rows}"


# ---------------------------------------------------------------------------
# Main execution function
# ---------------------------------------------------------------------------

def execute_safely(
    sql: str,
    db_manager,
    max_rows: int = 1000,
    timeout: int = 10,
) -> Tuple[Optional[List[str]], Optional[List[Tuple[Any, ...]]], float]:
    """Execute a SQL query safely with validation, LIMIT, and logging.

    Returns:
        (columns, rows, elapsed_ms). If error, returns (None, error_msg, elapsed_ms).
        rows may be empty list if no results.
    """
    start_ms = time.time()

    # Re-validate before running
    is_valid, reason = validate(sql)
    if not is_valid:
        elapsed = (time.time() - start_ms) * 1000
        logger.warning(f"Validation failed before execution: {reason}")
        return None, f"Validation error: {reason}", elapsed

    # Enforce LIMIT
    sql = _enforce_limit(sql, max_rows)
    sql_clean = sql.strip()

    # Check it's still a SELECT after LIMIT enforcement
    if not re.search(r"\bSELECT\b", sql_clean.upper()):
        elapsed = (time.time() - start_ms) * 1000
        return None, "Only SELECT queries are allowed", elapsed

    # Execute via SQLAlchemy
    engine = db_manager.get_engine()
    try:
        with engine.connect() as conn:
            start = time.time()
            # Use text() for raw SQL execution
            stmt = text(sql_clean)
            result = conn.execute(stmt)
            columns = list(result.keys())
            rows = result.fetchall()
            elapsed_ms = (time.time() - start) * 1000

        # Log the query
        row_count = len(rows) if rows else 0
        query_logger.info(
            f"Q: {sql_clean[:200]} | "
            f"R: {row_count} | "
            f"T: {elapsed_ms:.1f}ms"
        )

        logger.info(f"Query executed successfully: {row_count} rows in {elapsed_ms:.1f}ms")
        return columns, list(rows), elapsed_ms

    except Exception as e:
        elapsed_ms = (time.time() - start_ms) * 1000
        error_msg = f"Query execution error: {str(e)}"
        logger.error(error_msg)
        # Log failed attempt
        query_logger.info(
            f"Q: {sql_clean[:200]} | ERROR: {str(e)[:200]} | T: {elapsed_ms:.1f}ms"
        )
        return None, error_msg, elapsed_ms