"""
Tests for the SQL Executor.

In-memory SQLite, insert data, execute, assert rows;
test row-limit enforcement.
"""

import sys
import sqlite3
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.executor import execute_safely
from src.database import DatabaseManager


def test_executor_basic_select():
    """Basic SELECT execution with in-memory SQLite."""
    # Create an in-memory DB with sample data
    db = DatabaseManager(db_url="sqlite:///:memory:")
    
    # Create a simple table and insert data
    engine = db.get_engine()
    with engine.connect() as conn:
        conn.execute("""
            CREATE TABLE test_table (
                id INTEGER PRIMARY KEY,
                name TEXT,
                value INTEGER
            )
        """)
        conn.execute("INSERT INTO test_table (name, value) VALUES ('Alice', 100)")
        conn.execute("INSERT INTO test_table (name, value) VALUES ('Bob', 200)")
        conn.execute("INSERT INTO test_table (name, value) VALUES ('Charlie', 300)")
        conn.commit()
    
    # Execute a SELECT query
    sql = "SELECT name, value FROM test_table WHERE value > 50"
    columns, rows, elapsed_ms = execute_safely(sql, db, max_rows=1000)
    
    assert columns is not None, "Expected columns to be returned"
    assert len(rows) == 3, f"Expected 3 rows, got {len(rows)}"
    assert rows[0][0] == "Alice", f"Expected Alice as first row, got {rows[0]}"
    print("  ✅ test_executor_basic_select")


def test_executor_limit_enforcement():
    """Test that LIMIT is enforced when no LIMIT in SQL."""
    db = DatabaseManager(db_url="sqlite:///:memory:")
    
    engine = db.get_engine()
    with engine.connect() as conn:
        conn.execute("""
            CREATE TABLE numbers (val INTEGER)
        """)
        # Insert 10 rows
        for i in range(1, 11):
            conn.execute("INSERT INTO numbers (val) VALUES (i)")
        conn.commit()
    
    # Query without LIMIT - should enforce max_rows
    sql = "SELECT val FROM numbers"
    columns, rows, elapsed_ms = execute_safely(sql, db, max_rows=3)
    
    assert len(rows) == 3, f"Expected 3 rows due to LIMIT, got {len(rows)}"
    print("  ✅ test_executor_limit_enforcement")


def test_executor_no_duplicate_limit():
    """Test that existing LIMIT is respected and not doubled."""
    db = DatabaseManager(db_url="sqlite:///:memory:")
    
    engine = db.get_engine()
    with engine.connect() as conn:
        conn.execute("CREATE TABLE t (val INTEGER)")
        conn.execute("INSERT INTO t (val) VALUES (1)")
        conn.commit()
    
    # Query with existing LIMIT
    sql = "SELECT val FROM numbers LIMIT 5"  # Note: table doesn't exist but let's test the logic
    # Actually let's use a valid table
    with engine.connect() as conn:
        conn.execute("DROP TABLE IF EXISTS t")
        conn.execute("CREATE TABLE t (val INTEGER)")
        for i in range(1, 20):
            conn.execute("INSERT INTO t (val) VALUES (i)")
        conn.commit()
    
    sql = "SELECT val FROM t LIMIT 10"
    columns, rows, elapsed_ms = execute_safely(sql, db, max_rows=100)
    
    # Should return only 10 rows due to existing LIMIT
    assert len(rows) == 10, f"Expected 10 rows, got {len(rows)}"
    print("  ✅ test_executor_no_duplicate_limit")


def test_executor_validation_failure():
    """Test that invalid SQL fails execution."""
    db = DatabaseManager(db_url="sqlite:///:memory:")
    
    # Try to execute DROP (should be caught by validator)
    sql = "DROP TABLE IF EXISTS test"
    columns, rows, elapsed_ms = execute_safely(sql, db, max_rows=1000)
    
    # Should return None for columns/rows due to validation failure
    assert columns is None, f"Expected None columns for invalid SQL, got {columns}"
    assert "Validation error" in str(rows) or "DROP" in str(rows), \
        f"Expected validation error message, got: {rows}"
    print("  ✅ test_executor_validation_failure")


def test_executor_datetime_chart_data():
    """Test executor returns data that can be charted."""
    db = DatabaseManager(db_url="sqlite:///:memory:")
    
    engine = db.get_engine()
    with engine.connect() as conn:
        conn.execute("""
            CREATE TABLE sales (
                sale_date TEXT,
                amount REAL
            )
        """)
        # Insert dates and amounts
        import random
        from datetime import date, timedelta
        start = date.today() - timedelta(days=30)
        for i in range(31):
            d = start + timedelta(days=i)
            conn.execute(
                "INSERT INTO sales (sale_date, amount) VALUES (?, ?)",
                (d.isoformat(), round(random.uniform(100, 1000), 2))
            )
        conn.commit()
    
    sql = "SELECT sale_date, amount FROM sales"
    columns, rows, elapsed_ms = execute_safely(sql, db, max_rows=1000)
    
    assert columns is not None
    assert len(rows) == 31, f"Expected 31 rows, got {len(rows)}"
    print("  ✅ test_executor_datetime_chart_data")


if __name__ == "__main__":
    print("Running executor tests...\n")
    test_executor_basic_select()
    test_executor_limit_enforcement()
    test_executor_no_duplicate_limit()
    test_executor_validation_failure()
    test_executor_datetime_chart_data()
    print("\n✅ All executor tests passed!")