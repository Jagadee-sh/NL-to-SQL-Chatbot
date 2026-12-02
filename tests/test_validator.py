"""
Tests for the SQL Validator.

12+ cases: valid SELECT, block DROP, block DELETE, block comments,
block multi-statement, allow WITH, etc.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.validator import validate


def test_validator_valid_select():
    """Valid simple SELECT."""
    sql = "SELECT * FROM customers"
    is_valid, reason = validate(sql)
    assert is_valid, f"Expected valid, got reason: {reason}"
    print("  ✅ test_validator_valid_select")


def test_validator_block_drop():
    """Block DROP TABLE."""
    sql = "DROP TABLE customers"
    is_valid, reason = validate(sql)
    assert not is_valid, f"Expected invalid, got valid"
    assert "DROP" in reason.upper(), f"Expected DROP reason, got: {reason}"
    print("  ✅ test_validator_block_drop")


def test_validator_block_delete():
    """Block DELETE."""
    sql = "DELETE FROM orders WHERE amount > 100"
    is_valid, reason = validate(sql)
    assert not is_valid, f"Expected invalid, got valid"
    assert "DELETE" in reason.upper()
    print("  ✅ test_validator_block_delete")


def test_validator_block_update():
    """Block UPDATE."""
    sql = "UPDATE customers SET name = 'Alice' WHERE id = 1"
    is_valid, reason = validate(sql)
    assert not is_valid, f"Expected invalid, got valid"
    assert "UPDATE" in reason.upper()
    print("  ✅ test_validator_block_update")


def test_validator_block_insert():
    """Block INSERT."""
    sql = "INSERT INTO customers (name, email) VALUES ('Alice', 'alice@test.com')"
    is_valid, reason = validate(sql)
    assert not is_valid, f"Expected invalid, got valid"
    assert "INSERT" in reason.upper()
    print("  ✅ test_validator_block_insert")


def test_validator_block_alter():
    """Block ALTER TABLE."""
    sql = "ALTER TABLE customers ADD COLUMN phone TEXT"
    is_valid, reason = validate(sql)
    assert not is_valid, f"Expected invalid, got valid"
    assert "ALTER" in reason.upper()
    print("  ✅ test_validator_block_alter")


def test_validator_block_create():
    """Block CREATE TABLE."""
    sql = "CREATE TABLE new_table (id INTEGER)"
    is_valid, reason = validate(sql)
    assert not is_valid, f"Expected invalid, got valid"
    assert "CREATE" in reason.upper()
    print("  ✅ test_validator_block_create")


def test_validator_block_grant():
    """Block GRANT."""
    sql = "GRANT SELECT ON customers TO public"
    is_valid, reason = validate(sql)
    assert not is_valid, f"Expected invalid, got valid"
    assert "GRANT" in reason.upper()
    print("  ✅ test_validator_block_grant")


def test_validator_block_revoke():
    """Block REVOKE."""
    sql = "REVOKE SELECT ON customers FROM public"
    is_valid, reason = validate(sql)
    assert not is_valid, f"Expected invalid, got valid"
    assert "REVOKE" in reason.upper()
    print("  ✅ test_validator_block_revoke")


def test_validator_block_comments_dash():
    """Block SQL comments --."""
    sql = "SELECT * FROM customers -- this is a comment"
    is_valid, reason = validate(sql)
    assert not is_valid, f"Expected invalid, got valid"
    assert "--" in reason
    print("  ✅ test_validator_block_comments_dash")


def test_validator_block_comments_hash():
    """Block hash-style comments #."""
    sql = "SELECT * FROM customers # this is a comment"
    is_valid, reason = validate(sql)
    assert not is_valid, f"Expected invalid, got valid"
    assert "#" in reason
    print("  ✅ test_validator_block_comments_hash")


def test_validator_block_multi_statement():
    """Block multiple statements."""
    sql = "SELECT * FROM customers; SELECT * FROM orders"
    is_valid, reason = validate(sql)
    assert not is_valid, f"Expected invalid, got valid"
    assert "multiple" in reason.lower() or "statement" in reason.lower()
    print("  ✅ test_validator_block_multi_statement")


def test_validator_allow_with():
    """Allow WITH (CTE)."""
    sql = "WITH temp AS (SELECT * FROM customers) SELECT * FROM temp"
    is_valid, reason = validate(sql)
    assert is_valid, f"Expected valid, got reason: {reason}"
    print("  ✅ test_validator_allow_with")


def test_validator_valid_with_select():
    """Valid SELECT with WHERE."""
    sql = "SELECT name FROM customers WHERE city = 'Delhi'"
    is_valid, reason = validate(sql)
    assert is_valid, f"Expected valid, got reason: {reason}"
    print("  ✅ test_validator_valid_with_select")


def test_validator_empty():
    """Reject empty SQL."""
    sql = ""
    is_valid, reason = validate(sql)
    assert not is_valid, f"Expected invalid for empty, got valid"
    print("  ✅ test_validator_empty")