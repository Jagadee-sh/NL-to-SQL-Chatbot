"""
SQL Validator.

Validates generated SQL against security and syntax rules.

Rules:
- Non-empty.
- Starts with SELECT or WITH (case-insensitive).
- Reject if contains: DROP, DELETE, UPDATE, INSERT, ALTER, TRUNCATE, CREATE,
  GRANT, REVOKE, EXEC.
- Reject if contains SQL comments (--, /*, #).
- Reject multiple statements.
- Allow safe functions (COUNT, SUM, AVG, MAX, MIN) in SELECT.

Returns (True, "") or (False, reason).
"""

import re
from typing import Tuple


def validate(sql: str) -> Tuple[bool, str]:
    """Validate a SQL string and return (is_valid, reason).

    If valid: returns (True, "").
    If invalid: returns (False, reason_description).
    """
    if not sql or not sql.strip():
        return False, "SQL is empty"

    sql_stripped = sql.strip()

    # Rule: non-empty check
    if not sql_stripped:
        return False, "SQL is empty after stripping"

    # Rule: must start with SELECT or WITH (case-insensitive)
    if not re.search(r"^(SELECT|WITH)\b", sql_stripped, re.IGNORECASE):
        return False, "SQL must start with SELECT or WITH"

    # Rule: reject dangerous statements
    dangerous_keywords = [
        "DROP", "DELETE", "UPDATE", "INSERT", "ALTER",
        "TRUNCATE", "CREATE", "GRANT", "REVOKE", "EXEC",
    ]
    sql_upper = sql_stripped.upper()

    for kw in dangerous_keywords:
        # Check for whole-word match (not as part of another word like SELECT)
        if re.search(rf"\b{kw}\b", sql_upper):
            return False, f"Dangerous SQL keyword detected: {kw}"

    # Rule: reject SQL comments
    # Check for -- comments (not inside string literals, but simple check)
    if re.search(r"--", sql_stripped):
        # Double-check it's not inside a string (e.g., 'string with --')
        # Simple heuristic: if there's an odd number of quotes before the --, it's inside a string
        # For now, just flag any -- occurrence
        return False, "SQL comments (--) are not allowed"

    # Check for /* ... */ block comments
    if re.search(r"/\*", sql_stripped) or re.search(r"\*/", sql_stripped):
        return False, "Block SQL comments (/* */) are not allowed"

    # Check for # comments (SQL style in some dialects)
    if re.search(r"#\s", sql_stripped):
        return False, "Hash-style comments (#) are not allowed"

    # Rule: reject multiple statements (simple semicolon count outside strings)
    # Count semicolons not inside single quotes
    in_quote = False
    semicolon_count = 0
    for char in sql_stripped:
        if char == "'":
            in_quote = not in_quote
        elif char == ";" and not in_quote:
            semicolon_count += 1
    if semicolon_count >= 1:
        return False, "Multiple SQL statements are not allowed"

    # Additional: allow safe aggregate functions but warn on others
    # (This is permissive; the executor also enforces limits.)

    return True, ""