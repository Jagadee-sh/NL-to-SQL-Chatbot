"""
NL-to-SQL Orchestrator.

Defines convert() — the main entry point that decides whether to use
rule-based parsing or fallback to a local model.

Pipeline:
1. Parse intent with rule-based IntentParser.
2. Try template matcher → build SQL.
3. If SQL is valid & non-empty → return (sql, "rule-based").
4. If no match and use_fallback=True → call LocalModel.generate().
5. Clean and return (sql, method).
"""

import re
from dataclasses import dataclass
from typing import Tuple, Optional, Any

from .intent_parser import Intent, IntentParser
from .template_matcher import build_sql as tm_build_sql
from .local_model import generate as lm_generate, is_available as lm_is_available
from .validator import validate
from .executor import execute_safely

# Import settings
from .config import settings


def clean_sql_output(sql: str) -> str:
    """Clean SQL output: strip markdown fences, trim semicolons, uppercase keywords."""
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


def convert(
    question: str,
    schema: str,
    db_manager,
    use_fallback: bool = False,
) -> Tuple[Optional[str], str]:
    """Convert a natural language question to SQL.

    Pipeline:
    1. Parse intent with rule-based parser.
    2. Try template matcher → build SQL.
    3. If SQL is valid & non-empty (validator passes) → return (sql, "rule-based").
    4. If no match and use_fallback=True and local model available → call LocalModel.
    5. Clean SQL and return (sql, method).

    Returns (sql_str, method_name). sql_str may be None if generation failed.
    """
    if not question or not question.strip():
        return ("", "empty_question")

    # ------------------------------------------------------------------
    # Step 1: Parse intent with rule-based parser
    # ------------------------------------------------------------------
    parser = IntentParser(schema=schema)
    intent = parser.parse(question)

    logger.info(
        f"Parsed intent: action={intent.action}, tables={intent.tables}, "
        f"columns={intent.columns}, filters={intent.filters}"
    )

    # ------------------------------------------------------------------
    # Step 2: Try template matcher (rule-based SQL builder)
    # ------------------------------------------------------------------
    sql = tm_build_sql(intent, schema)

    # Clean the SQL
    sql = clean_sql_output(sql)

    # ------------------------------------------------------------------
    # Step 3: Validate the generated SQL
    # ------------------------------------------------------------------
    is_valid, validation_reason = validate(sql)

    if is_valid and sql.strip().upper().startswith("SELECT"):
        logger.info(f"Rule-based SQL generated and validated: {sql[:100]}...")
        return (sql, "rule-based")

    # ------------------------------------------------------------------
    # Step 4: Fallback to local model if enabled
    # ------------------------------------------------------------------
    if use_fallback and settings.USE_LOCAL_MODEL_FALLBACK:
        if lm_is_available():
            logger.info("Falling back to local model...")
            sql_fb = lm_generate(question, schema)

            # Clean fallback SQL
            sql_fb = clean_sql_output(sql_fb)

            # Validate fallback SQL
            is_valid_fb, reason_fb = validate(sql_fb)
            if is_valid_fb and sql_fb.strip().upper().startswith("SELECT"):
                logger.info(
                    f"Fallback SQL generated and validated: {sql_fb[:100]}..."
                )
                return (sql_fb, "local_model_fallback")
            else:
                logger.warning(
                    f"Fallback SQL failed validation: {reason_fb}"
                )
        else:
            logger.warning("Local model fallback requested but model not available.")

    # ------------------------------------------------------------------
    # Step 5: Return what we have (may be invalid, but we return anyway)
    # ------------------------------------------------------------------
    # If we have some SQL from templates, return it with a warning
    if sql and sql.strip():
        logger.warning(
            f"Returning template SQL that may fail validation: {sql[:100]}..."
        )
        return (sql, "rule-based-template")

    # No SQL generated
    logger.error(f"Could not generate SQL for question: {question}")
    return (None, "no_sql_generated")


# ------------------------------------------------------------------
# Convenience wrapper that also executes and returns results
# ------------------------------------------------------------------
def convert_and_execute(
    question: str,
    schema: str,
    db_manager,
    use_fallback: bool = False,
    max_rows: int = 1000,
) -> Tuple[Optional[str], str, Optional[Any], int]:
    """Convert question to SQL, execute it, and return (sql, method, df, elapsed_ms).

    Returns:
        - sql: the generated SQL string (or None)
        - method: the method used ("rule-based", "local_model_fallback", etc.)
        - df: pandas DataFrame with query results (None if execution failed)
        - elapsed_ms: execution time in milliseconds
    """
    sql, method = convert(question, schema, db_manager, use_fallback=use_fallback)

    if sql is None:
        return (None, method, None, 0)

    # Execute the SQL
    try:
        from pandas import DataFrame
        columns, rows, elapsed_ms = execute_safely(
            sql, db_manager, max_rows=max_rows
        )
        df = DataFrame(rows, columns=columns) if rows else DataFrame()
        return (sql, method, df, elapsed_ms)
    except Exception as e:
        logger.error(f"Execution error: {e}")
        return (sql, method, None, 0)