import re
import logging
from typing import Any, Optional


def setup_logger(name: str = "nl2sql", level: str = "INFO") -> logging.Logger:
    """Set up and return a configured logger."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    return logger


logger = setup_logger()


def clean_sql(sql: str) -> str:
    """Clean SQL string: strip markdown fences, trim semicolons, uppercase keywords."""
    if not sql:
        return sql
    # Strip markdown code fences ```sql ... ```
    sql = re.sub(r"^```sql\s*", "", sql, flags=re.IGNORECASE | re.DOTALL)
    sql = re.sub(r"\s*```$", "", sql, flags=re.IGNORECASE | re.DOTALL)
    # Strip leading/trailing whitespace
    sql = sql.strip()
    # Remove trailing semicolon
    sql = sql.rstrip(";").strip()
    return sql


def format_results(rows: Any, columns: Any) -> str:
    """Format query results for display."""
    if not rows:
        return "No results found."
    if columns:
        lines = [" | ".join(str(c) for c in columns)]
        for row in rows[:10]:
            lines.append(" | ".join(str(v) if v is not None else "" for v in row))
        return "\n".join(lines)
    return str(rows)


def safe_import(module_name: str, fallback: Any = None) -> Any:
    """Try to import a module; return fallback on failure."""
    try:
        __import__(module_name)
        return __import__(module_name)
    except ImportError:
        return fallback