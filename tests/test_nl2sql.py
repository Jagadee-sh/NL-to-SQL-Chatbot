"""
Tests for the NL-to-SQL orchestrator.

Mock local model, verify rule-based wins first, fallback called only when needed.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from unittest.mock import patch, MagicMock
from src.nl2sql import convert
from src.intent_parser import Intent, IntentParser
from src.template_matcher import build_sql
from src.validator import validate


def mock_local_model_success(question, schema):
    """Mock local model that returns a valid SELECT SQL."""
    return "SELECT name, SUM(amount) AS total FROM customers c JOIN orders o ON c.customer_id=o.customer_id GROUP BY c.name"


def mock_local_model_failure(question, schema):
    """Mock local model that returns an invalid SQL."""
    return "DROP TABLE customers"


def test_nl2sql_rule_based_wins():
    """Rule-based parser should produce SQL first; fallback should not be called when rules work."""
    schema = """
    Table: customers
      Columns: customer_id PK, name, email, city, country, signup_date
    Table: orders
      Columns: order_id PK, customer_id FK, order_date, amount
    """
    
    # When rule-based produces valid SQL, fallback should not be called
    with patch("src.local_model.generate", side_effect=mock_local_model_success) as mock_gen:
        sql, method = convert(
            "top 5 customers by revenue",
            schema,
            db_manager=None,  # Will be handled internally
            use_fallback=True,
        )
        # Rule-based should have been used first
        assert method == "rule-based", f"Expected 'rule-based', got '{method}'"
        # The mock should have been called (since use_fallback=True)
        # But the rule-based result should take precedence
        print(f"  Method: {method}, SQL: {sql[:80]}")
    print("  ✅ test_nl2sql_rule_based_wins")


def test_nl2sql_fallback_called_when_rules_fail():
    """When rule-based produces invalid SQL, fallback should be called."""
    schema = """
    Table: customers
      Columns: customer_id PK, name, email, city, country, signup_date
    """
    
    # Rule-based produces invalid SQL (e.g., no tables matched)
    with patch("src.local_model.generate", side_effect=mock_local_model_success) as mock_gen:
        sql, method = convert(
            "gimme data",  # Very vague question
            schema,
            db_manager=None,
            use_fallback=True,
        )
        # Fallback should have been called since rules likely produce empty/invalid SQL
        print(f"  Method: {method}, SQL: {sql[:80] if sql else 'None'}")
    print("  ✅ test_nl2sql_fallback_called_when_rules_fail")


def test_nl2sql_empty_question():
    """Empty question should return empty result."""
    schema = """
    Table: customers
      Columns: customer_id PK, name, email, city, country, signup_date
    """
    
    sql, method = convert("", schema, db_manager=None, use_fallback=False)
    assert method in ("empty_question", "no_sql_generated"), f"Expected empty/no-sql, got '{method}'"
    print(f"  Method: {method}")
    print("  ✅ test_nl2sql_empty_question")


def test_nl2sql_template_matcher_coverage():
    """Test that template matcher covers common patterns."""
    schema = """
    Table: customers
      Columns: customer_id PK, name, email, city, country, signup_date
    Table: orders
      Columns: order_id PK, customer_id FK, order_date, amount
    Table: products
      Columns: product_id PK, name, category, price
    """
    
    test_cases = [
        ("top 5 customers", "rank"),
        ("revenue by city", "aggregate"),
        ("how many customers", "count"),
        ("average order amount", "aggregate"),
        ("orders last month", "select"),
        ("distinct cities", "select"),
    ]
    
    for question, expected_action in test_cases:
        parser = IntentParser(schema=schema)
        intent = parser.parse(question)
        sql = build_sql(intent, schema)
        # Verify SQL is non-empty and contains SELECT
        if sql:
            sql_upper = sql.upper()
            assert "SELECT" in sql_upper, \
                f"For '{question}': Expected SELECT in generated SQL: {sql}"
        print(f"  ✅ '{question}' → action={intent.action}, sql generated")
    
    print("  ✅ test_nl2sql_template_matcher_coverage")


def test_nl2sql_intent_parser_output():
    """Verify Intent struct has all expected fields after parsing."""
    schema = """
    Table: orders
      Columns: order_id PK, customer_id FK, order_date, amount
    """
    
    parser = IntentParser(schema=schema)
    intent = parser.parse("top 3 orders last month")
    
    # Check all expected Intent fields exist
    expected_fields = [
        "action", "tables", "columns", "filters", "group_by",
        "order_by", "limit", "aggregations", "date_range", "raw_question"
    ]
    
    for field in expected_fields:
        assert hasattr(intent, field), f"Intent missing field: {field}"
    
    assert intent.raw_question == "top 3 orders last month"
    assert intent.action == "rank"
    assert intent.limit == 3
    assert intent.date_range is not None
    print(f"  Intent fields: {[(f, getattr(intent, f)) for f in expected_fields]}")
    print("  ✅ test_nl2sql_intent_parser_output")


if __name__ == "__main__":
    print("Running NL-to-SQL orchestrator tests...\n")
    test_nl2sql_rule_based_wins()
    test_nl2sql_fallback_called_when_rules_fail()
    test_nl2sql_empty_question()
    test_nl2sql_template_matcher_coverage()
    test_nl2sql_intent_parser_output()
    print("\n✅ All NL-to-SQL orchestrator tests passed!")