"""
Tests for the Template Matcher (rule-based SQL builder).

Given intents → expect specific SQL substrings (SELECT, GROUP BY, ORDER BY ... DESC, LIMIT 5).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dataclasses import dataclass
from src.intent_parser import Intent, IntentParser
from src.template_matcher import build_sql


def test_template_top_n():
    """TOP_N template: top 5 customers by revenue."""
    schema = """
    Table: customers
      Columns: customer_id PK, name, email, city, country, signup_date
    Table: orders
      Columns: order_id PK, customer_id FK, order_date, amount
    """
    parser = IntentParser(schema=schema)
    intent = parser.parse("top 5 customers")
    sql = build_sql(intent, schema)
    # Should contain SELECT, FROM, ORDER BY ... DESC, LIMIT 5
    sql_upper = sql.upper()
    assert "SELECT" in sql_upper, f"Expected SELECT in: {sql}"
    assert "FROM" in sql_upper, f"Expected FROM in: {sql}"
    assert "LIMIT" in sql_upper, f"Expected LIMIT in: {sql}"
    # The LIMIT value should be 5 or at least present
    assert "LIMIT 5" in sql or "LIMIT 5" in sql.upper(), f"Expected LIMIT 5 in: {sql}"
    print("  ✅ test_template_top_n")


def test_template_bottom_n():
    """BOTTOM_N template: bottom 3 products by price."""
    schema = """
    Table: products
      Columns: product_id PK, name, category, price
    """
    parser = IntentParser(schema=schema)
    intent = parser.parse("bottom 3 products by price")
    sql = build_sql(intent, schema)
    sql_upper = sql.upper()
    assert "SELECT" in sql_upper
    assert "FROM" in sql_upper
    assert "LIMIT" in sql_upper
    assert "ASC" in sql_upper, f"Expected ASC for bottom N in: {sql}"
    print("  ✅ test_template_bottom_n")


def test_template_count():
    """COUNT template: how many customers."""
    schema = """
    Table: customers
      Columns: customer_id PK, name, email, city, country, signup_date
    """
    parser = IntentParser(schema=schema)
    intent = Intent(action="count", tables=["customers"], raw_question="how many customers")
    sql = build_sql(intent, schema)
    sql_upper = sql.upper()
    assert "SELECT" in sql_upper
    assert "COUNT" in sql_upper
    assert "FROM" in sql_upper
    print("  ✅ test_template_count")


def test_template_sum():
    """SUM template: total revenue."""
    schema = """
    Table: orders
      Columns: order_id PK, customer_id FK, order_date, amount
    """
    parser = IntentParser(schema=schema)
    intent = Intent(action="aggregate", tables=["orders"], aggregations=["sum"], columns=["amount"], raw_question="total revenue")
    sql = build_sql(intent, schema)
    sql_upper = sql.upper()
    assert "SELECT" in sql_upper
    assert "SUM" in sql_upper
    print("  ✅ test_template_sum")


def test_template_avg():
    """AVG template: average order amount."""
    schema = """
    Table: orders
      Columns: order_id PK, customer_id FK, order_date, amount
    """
    parser = IntentParser(schema=schema)
    intent = Intent(action="aggregate", tables=["orders"], aggregations=["avg"], columns=["amount"], raw_question="avg order amount")
    sql = build_sql(intent, schema)
    sql_upper = sql.upper()
    assert "SELECT" in sql_upper
    assert "AVG" in sql_upper
    print("  ✅ test_template_avg")


def test_template_group_by():
    """GROUP_BY_AGG template: revenue by city."""
    schema = """
    Table: customers
      Columns: customer_id PK, name, email, city, country, signup_date
    Table: orders
      Columns: order_id PK, customer_id FK, order_date, amount
    """
    parser = IntentParser(schema=schema)
    intent = parser.parse("revenue by city")
    sql = build_sql(intent, schema)
    sql_upper = sql.upper()
    assert "SELECT" in sql_upper
    assert "GROUP BY" in sql_upper, f"Expected GROUP BY in: {sql}"
    print("  ✅ test_template_group_by")


def test_template_date_range():
    """DATE_RANGE_FILTER template: orders last month."""
    schema = """
    Table: orders
      Columns: order_id PK, customer_id FK, order_date, amount
    """
    parser = IntentParser(schema=schema)
    intent = parser.parse("orders last month")
    sql = build_sql(intent, schema)
    sql_upper = sql.upper()
    assert "SELECT" in sql_upper
    assert "WHERE" in sql_upper, f"Expected WHERE in: {sql}"
    # Should have date filter
    print(f"  Generated SQL: {sql}")
    print("  ✅ test_template_date_range")


def test_template_join_two_tables():
    """JOIN_TWO_TABLES template: customers who bought something."""
    schema = """
    Table: customers
      Columns: customer_id PK, name, email, city, country, signup_date
    Table: orders
      Columns: order_id PK, customer_id FK, order_date, amount
    """
    parser = IntentParser(schema=schema)
    intent = Intent(action="join", tables=["customers", "orders"], raw_question="customers who bought")
    sql = build_sql(intent, schema)
    sql_upper = sql.upper()
    assert "SELECT" in sql_upper
    assert "JOIN" in sql_upper, f"Expected JOIN in: {sql}"
    print(f"  Generated SQL: {sql}")
    print("  ✅ test_template_join_two_tables")


def test_template_between_range():
    """BETWEEN_RANGE template: orders between 100 and 500."""
    schema = """
    Table: orders
      Columns: order_id PK, customer_id FK, order_date, amount
    """
    parser = IntentParser(schema=schema)
    intent = parser.parse("orders between 100 and 500")
    sql = build_sql(intent, schema)
    sql_upper = sql.upper()
    assert "SELECT" in sql_upper
    assert "BETWEEN" in sql_upper, f"Expected BETWEEN in: {sql}"
    print(f"  Generated SQL: {sql}")
    print("  ✅ test_template_between_range")


def test_template_like_search():
    """LIKE_SEARCH template: products containing 'phone'."""
    schema = """
    Table: products
      Columns: product_id PK, name, category, price
    """
    parser = IntentParser(schema=schema)
    intent = Intent(action="select", tables=["products"],
                    columns=["name"], raw_question="products containing phone")
    # Set up filters for LIKE
    intent.filters = [["name LIKE '%phone%'"]] if not intent.filters else intent.filters
    sql = build_sql(intent, schema)
    sql_upper = sql.upper()
    assert "SELECT" in sql_upper
    assert "LIKE" in sql_upper, f"Expected LIKE in: {sql}"
    print(f"  Generated SQL: {sql}")
    print("  ✅ test_template_like_search")


def test_template_having_filter():
    """HAVING_FILTER template: cities with more than 10 customers."""
    schema = """
    Table: customers
      Columns: customer_id PK, name, email, city, country, signup_date
    """
    parser = IntentParser(schema=schema)
    intent = Intent(
        action="aggregate",
        tables=["customers"],
        group_by="city",
        aggregations=["count"],
        columns=["city", "COUNT(*)"],
        raw_question="cities with more than 10 customers",
        limit=10,
    )
    sql = build_sql(intent, schema)
    sql_upper = sql.upper()
    assert "SELECT" in sql_upper
    assert "HAVING" in sql_upper, f"Expected HAVING in: {sql}"
    print(f"  Generated SQL: {sql}")
    print("  ✅ test_template_having_filter")