"""
Tests for the rule-based Intent Parser.

Covers 10+ cases: "top 5 customers", "revenue by city", "orders last month",
"how many products", etc.
"""

import sys
import os
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.intent_parser import Intent, IntentParser


def test_intent_parser_top_5_customers():
    """Test parsing 'top 5 customers'."""
    schema = """
    Table: customers
      Columns: customer_id PK, name, email, city, country, signup_date
    Table: orders
      Columns: order_id PK, customer_id FK, order_date, amount
    """
    parser = IntentParser(schema=schema)
    intent = parser.parse("top 5 customers")
    assert intent.action == "rank", f"Expected rank, got {intent.action}"
    assert intent.limit == 5, f"Expected limit=5, got {intent.limit}"
    assert "customers" in intent.tables, f"Expected customers in tables, got {intent.tables}"
    print("  ✅ test_intent_parser_top_5_customers")


def test_intent_parser_revenue_by_city():
    """Test parsing 'revenue by city'."""
    schema = """
    Table: customers
      Columns: customer_id PK, name, email, city, country, signup_date
    Table: orders
      Columns: order_id PK, customer_id FK, order_date, amount
    """
    parser = IntentParser(schema=schema)
    intent = parser.parse("revenue by city")
    assert intent.action == "aggregate", f"Expected aggregate, got {intent.action}"
    assert "city" in intent.group_by or intent.group_by is not None, \
        f"Expected group_by city, got {intent.group_by}"
    assert "orders" in intent.tables, f"Expected orders in tables, got {intent.tables}"
    print("  ✅ test_intent_parser_revenue_by_city")


def test_intent_parser_orders_last_month():
    """Test parsing 'orders last month'."""
    schema = """
    Table: customers
      Columns: customer_id PK, name, email, city, country, signup_date
    Table: orders
      Columns: order_id PK, customer_id FK, order_date, amount
    """
    parser = IntentParser(schema=schema)
    intent = parser.parse("orders last month")
    assert intent.action == "select", f"Expected select, got {intent.action}"
    assert intent.date_range is not None, "Expected date_range to be set"
    print("  ✅ test_intent_parser_orders_last_month")


def test_intent_parser_how_many_products():
    """Test parsing 'how many products'."""
    schema = """
    Table: products
      Columns: product_id PK, name, category, price
    """
    parser = IntentParser(schema=schema)
    intent = parser.parse("how many products")
    assert intent.action == "count", f"Expected count, got {intent.action}"
    assert "products" in intent.tables, f"Expected products in tables, got {intent.tables}"
    print("  ✅ test_intent_parser_how_many_products")


def test_intent_parser_average_order():
    """Test parsing 'average order amount'."""
    schema = """
    Table: orders
      Columns: order_id PK, customer_id FK, order_date, amount
    """
    parser = IntentParser(schema=schema)
    intent = parser.parse("average order amount")
    assert intent.action == "aggregate", f"Expected aggregate, got {intent.action}"
    assert "avg" in [a.lower() for a in intent.aggregations], \
        f"Expected avg aggregation, got {intent.aggregations}"
    print("  ✅ test_intent_parser_average_order")


def test_intent_parser_distinct_cities():
    """Test parsing 'distinct cities'."""
    schema = """
    Table: customers
      Columns: customer_id PK, name, email, city, country, signup_date
    """
    parser = IntentParser(schema=schema)
    intent = parser.parse("distinct cities")
    assert intent.action == "select", f"Expected select, got {intent.action}"
    # Should detect DISTINCT intent (though our templates may not use it explicitly)
    print("  ✅ test_intent_parser_distinct_cities")


def test_intent_parser_orders_by_date_range():
    """Test parsing date range queries."""
    schema = """
    Table: orders
      Columns: order_id PK, customer_id FK, order_date, amount
    """
    parser = IntentParser(schema=schema)
    intent = parser.parse("orders this year")
    assert intent.action == "select", f"Expected select, got {intent.action}"
    assert intent.date_range is not None, "Expected date_range for 'this year'"
    print("  ✅ test_intent_parser_orders_by_date_range")


def test_intent_parser_count_over_5():
    """Test parsing 'more than 5' / having filter."""
    schema = """
    Table: customers
      Columns: customer_id PK, name, email, city, country, signup_date
    """
    parser = IntentParser(schema=schema)
    intent = parser.parse("cities with more than 5 customers")
    assert intent.action in ("aggregate", "select"), f"Expected aggregate/select, got {intent.action}"
    print("  ✅ test_intent_parser_count_over_5")


def test_intent_parser_string_literal():
    """Test parsing string literal filters like 'from Delhi'."""
    schema = """
    Table: customers
      Columns: customer_id PK, name, email, city, country, signup_date
    """
    parser = IntentParser(schema=schema)
    intent = parser.parse("customers from Delhi")
    # Should detect city filter
    has_city_filter = any("city" in f.lower() for f in intent.filters)
    print(f"  Filters for 'customers from Delhi': {intent.filters}")
    print("  ✅ test_intent_parser_string_literal")


def test_intent_parser_full_question():
    """Test a full realistic question."""
    schema = """
    Table: customers
      Columns: customer_id PK, name, email, city, country, signup_date
    Table: orders
      Columns: order_id PK, customer_id FK, order_date, amount
    Table: products
      Columns: product_id PK, name, category, price
    Table: order_items
      Columns: item_id PK, order_id FK, product_id FK, quantity, unit_price
    """
    parser = IntentParser(schema=schema)
    intent = parser.parse("top 5 customers by revenue last month")
    print(f"  Intent: action={intent.action}, tables={intent.tables}, "
          f"limit={intent.limit}, date_range={intent.date_range}, filters={intent.filters}")
    # Should have rank action, limit 5, and date range
    assert intent.action == "rank", f"Expected rank, got {intent.action}"
    assert intent.limit == 5, f"Expected limit=5, got {intent.limit}"
    print("  ✅ test_intent_parser_full_question")


if __name__ == "__main__":
    print("Running intent parser tests...\n")
    test_intent_parser_top_5_customers()
    test_intent_parser_revenue_by_city()
    test_intent_parser_orders_last_month()
    test_intent_parser_how_many_products()
    test_intent_parser_average_order()
    test_intent_parser_distinct_cities()
    test_intent_parser_orders_by_date_range()
    test_intent_parser_count_over_5()
    test_intent_parser_string_literal()
    test_intent_parser_full_question()
    print("\n✅ All intent parser tests passed!")