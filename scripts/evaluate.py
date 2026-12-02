"""
Evaluation script for NL-to-SQL accuracy.

For each Q→SQL pair in data/gold_set.json:
1. Run nl2sql.convert() → generate SQL.
2. Execute both generated SQL and gold SQL on the database.
3. Compare result sets.

Outputs:
- Prints a pretty table with: question, generated SQL, method, accuracy (match/mismatch),
  execution latency.
- Saves evaluation_report.json with overall stats.
"""

import json
import time
import sqlite3
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

# Add project root to path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.nl2sql import convert
from src.database import DatabaseManager
from src.config import settings


def load_gold_set(path: str = "data/gold_set.json") -> List[Dict[str, str]]:
    """Load the gold set of Q→SQL pairs."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_db_path() -> str:
    """Get the database path from settings."""
    # For evaluation, use the synthetic DB
    return settings.db_path


def execute_sql_on_db(sql: str, db_path: str) -> List[Tuple[Any, ...]]:
    """Execute SQL on the SQLite database and return rows."""
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.execute(sql)
        rows = cursor.fetchall()
        return rows
    finally:
        conn.close()


def compare_results(gen_rows: List[Tuple[Any, ...]],
                    gold_rows: List[Tuple[Any, ...]]) -> bool:
    """Compare two result sets (order-independent)."""
    # Sort both for comparison (handle order differences)
    gen_sorted = sorted([tuple(str(v) for v in r) for r in gen_rows])
    gold_sorted = sorted([tuple(str(v) for v in r) for r in gold_rows])
    return gen_sorted == gold_sorted


def run_evaluation(report_path: str = "evaluation_report.json") -> Dict[str, Any]:
    """Run full evaluation and return stats dict."""
    gold_set = load_gold_set()
    db_path = get_db_path()

    # Initialize DB manager
    db_manager = DatabaseManager(db_url=f"sqlite://{db_path}")

    results: List[Dict[str, Any]] = []
    total = len(gold_set)
    passed = 0
    total_latency = 0.0
    method_counts: Dict[str, int] = {}

    print(f"\n{'='*70}")
    print(f"NL-to-SQL Evaluation ({total} queries)")
    print(f"{'='*70}\n")

    for i, pair in enumerate(gold_set, 1):
        question = pair["question"]
        gold_sql = pair["sql"]

        # Time the conversion
        start = time.time()
        generated_sql, method = convert(
            question,
            "",  # schema - will be empty for rule-based
            db_manager,
            use_fallback=settings.USE_LOCAL_MODEL_FALLBACK,
        )
        latency = time.time() - start
        total_latency += latency

        method_counts[method] = method_counts.get(method, 0) + 1

        # Execute generated SQL
        gen_rows = execute_sql_on_db(generated_sql or "", db_path)

        # Execute gold SQL
        gold_rows = execute_sql_on_db(gold_sql, db_path)

        # Compare
        is_match = compare_results(gen_rows, gold_rows)
        if is_match:
            passed += 1

        # Truncate SQL for display
        gen_sql_display = (generated_sql or "FAILED")[:80]
        gold_sql_display = gold_sql[:80]

        results.append({
            "question": question,
            "generated_sql": generated_sql or "",
            "method": method,
            "gold_sql": gold_sql,
            "latency_ms": round(latency * 1000, 1),
            "result_match": is_match,
        })

        status = "✅" if is_match else "❌"
        print(f"[{i}/{total}] {status} | {method:30s} | "
              f"latency={latency*1000:6.1f}ms | "
              f"gen: {gen_sql_display} | "
              f"gold: {gold_sql_display}")

    # Compute stats
    accuracy_pct = (passed / total * 100) if total > 0 else 0
    avg_latency = (total_latency / total * 1000) if total > 0 else 0

    report = {
        "total_queries": total,
        "passed": passed,
        "failed": total - passed,
        "accuracy_percent": round(accuracy_pct, 2),
        "average_latency_ms": round(avg_latency, 1),
        "method_breakdown": method_counts,
        "per_query_results": results,
    }

    # Save report
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print(f"\n{'='*70}")
    print(f"Evaluation Summary:")
    print(f"  Accuracy: {passed}/{total} = {accuracy_pct:.1f}%")
    print(f"  Average Latency: {avg_latency:.1f}ms")
    print(f"  Method Breakdown: {method_counts}")
    print(f"  Report saved to {report_path}")
    print(f"{'='*70}\n")

    return report


def main() -> None:
    """Entry point."""
    import argparse
    parser = argparse.ArgumentParser(description="Evaluate NL-to-SQL accuracy")
    parser.add_argument("--report", default="evaluation_report.json",
                        help="Path to save evaluation report")
    args = parser.parse_args()
    run_evaluation(args.report)


if __name__ == "__main__":
    main()