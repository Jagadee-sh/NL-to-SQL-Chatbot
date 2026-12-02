"""
Rule-based Natural Language to Intent Parser.

Parses a user question into a structured Intent dataclass without generating SQL.
Used as the primary pipeline; fallback to local model if enabled and rules miss.

Keywords & patterns:
- top/bottom/highest/lowest/most/least
- sum, total, count, how many, average, avg, mean
- show, list, find, get, which, who
- where, in, from, between
- last, this, previous, month, year, week, day
- joins: who, which, that, joined
"""

import re
import logging
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any, Set

logger = logging.getLogger("nl2sql.intent_parser")


# ---------------------------------------------------------------------------
# Keyword dictionaries
# ---------------------------------------------------------------------------

# Core actions mapped to intent actions
ACTION_KEYWORDS = {
    "select": "select",
    "show": "select",
    "list": "select",
    "display": "select",
    "find": "select",
    "get": "select",
    "retrieve": "select",
    "who": "select",
    "which": "select",
}

AGGREGATION_KEYWORDS = {
    "sum": "sum",
    "total": "sum",
    "summarize": "sum",
    "total_sum": "sum",
    "count": "count",
    "how many": "count",
    "number of": "count",
    "average": "avg",
    "avg": "avg",
    "mean": "avg",
    "mean_value": "avg",
}

RANK_KEYWORDS = {
    "top": "rank",
    "bottom": "rank",
    "highest": "rank",
    "lowest": "rank",
    "most": "rank",
    "least": "rank",
}

FILTER_KEYWORDS = {
    "where": "filter",
    "in": "filter",
    "between": "filter",
    "over": "filter",
    "above": "filter",
    "below": "filter",
}

GROUPBY_KEYWORDS = {
    "group": "groupby",
    "by": "groupby",
    "per": "groupby",
}

DATE_KEYWORDS = {
    "last": "date",
    "this": "date",
    "previous": "date",
    "next": "date",
    "month": "date",
    "year": "date",
    "week": "date",
    "day": "date",
    "yesterday": "date",
    "today": "date",
    "january": "date",
    "february": "date",
    "march": "date",
    "april": "date",
    "may": "date",
    "june": "date",
    "july": "date",
    "august": "date",
    "september": "date",
    "october": "date",
    "november": "date",
    "december": "date",
    "q1": "date",
    "q2": "date",
    "q3": "date",
    "q4": "date",
}


@dataclass
class Intent:
    """Structured intent from parsing a natural language question."""

    action: str = "select"  # select/aggregate/count/rank/groupby/filter/join
    tables: List[str] = field(default_factory=list)
    columns: List[str] = field(default_factory=list)
    filters: List[str] = field(default_factory=list)
    group_by: Optional[str] = None
    order_by: Optional[str] = None
    limit: Optional[int] = None
    aggregations: List[str] = field(default_factory=list)
    date_range: Optional[str] = None
    raw_question: str = ""


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def _levenshtein(a: str, b: str) -> int:
    """Simple Levenshtein distance for fuzzy matching."""
    if not a or not b:
        return max(len(a), len(b))
    n, m = len(a), len(b)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        dp[i][0] = i
    for j in range(m + 1):
        dp[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            dp[i][j] = min(
                dp[i - 1][j] + 1,
                dp[i][j - 1] + 1,
                dp[i - 1][j - 1] + cost,
            )
    return dp[n][m]


def _fuzzy_match(word: str, candidates: List[str], threshold: int = 3) -> Optional[str]:
    """Fuzzily match a word against candidate schema names."""
    for cand in candidates:
        dist = _levenshtein(word.lower(), cand.lower())
        if dist <= threshold:
            return cand
    return None


# ---------------------------------------------------------------------------
# Intent Parser Main Class
# ---------------------------------------------------------------------------

class IntentParser:
    """Rule-based NL→Intent parser."""

    def __init__(self, schema: str = ""):
        self.schema = schema
        # Parse schema to extract table/column names
        self.tables: List[str] = []
        self.columns: Dict[str, List[str]] = {}  # table -> [cols]
        self._parse_schema(schema)

    def _parse_schema(self, schema: str) -> None:
        """Extract table and column names from schema string."""
        if not schema:
            return
        self.tables = []
        self.columns = {}
        # Match table definitions like "Table: customers\n  Columns: ..."
        table_blocks = re.split(r"Table:\s*", schema)
        for block in table_blocks:
            if not block.strip():
                continue
            # Get table name
            table_line = block.split("\n")[0].strip()
            if not table_line:
                continue
            table_name = table_line.replace("Table:", "").strip()
            self.tables.append(table_name)
            # Get columns
            col_match = re.search(r"Columns:\s*(.+)", block)
            if col_match:
                col_str = col_match.group(1)
                cols = [c.strip().split(" ")[0] for c in col_str.split(",") if c.strip()]
                self.columns[table_name] = cols

    def _extract_numbers(self, question: str) -> Dict[str, Any]:
        """Extract numeric values: top N, limit, last N days."""
        numbers: Dict[str, Any] = {}

        # top N
        m = re.search(r"\btop\s+(\d+)\b", question, re.IGNORECASE)
        if m:
            numbers["top_n"] = int(m.group(1))

        # limit N
        m = re.search(r"\blimit\s+(\d+)\b", question, re.IGNORECASE)
        if m:
            numbers["limit_n"] = int(m.group(1))

        # last N days
        m = re.search(r"last\s+(\d+)\s+day", question, re.IGNORECASE)
        if m:
            numbers["last_days"] = int(m.group(1))

        # highest/lowest N
        m = re.search(r"\b(highest|lowest)\s+(\d+)\b", question, re.IGNORECASE)
        if m:
            numbers["extreme_n"] = int(m.group(2))
            numbers["extreme_dir"] = m.group(1).lower()

        return numbers

    def _extract_dates(self, question: str) -> Optional[str]:
        """Extract date range filters and return a SQL-friendly condition string."""
        q = question.lower()

        # this year
        if re.search(r"\bthis\s+year\b", q):
            return "YEAR(order_date) = YEAR(CURRENT_DATE)"

        # last month
        if re.search(r"\blast\s+month\b", q):
            return "order_date >= DATE_SUB(CURRENT_DATE, INTERVAL 1 MONTH)"

        # yesterday
        if re.search(r"\byesterday\b", q):
            return "order_date = CURRENT_DATE - INTERVAL 1 DAY"

        # this month
        if re.search(r"\bthis\s+month\b", q):
            return "MONTH(order_date) = MONTH(CURRENT_DATE) AND YEAR(order_date) = YEAR(CURRENT_DATE)"

        # specific year 2024
        m = re.search(r"\b(\d{4})\b", question)
        if m and m.group(1) != "2024":
            year = m.group(1)
            if year.isdigit():
                return f"YEAR(order_date) = {year}"

        # month year Jan 2024
        m = re.search(r"\b(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{4})\b", q)
        if m:
            month_name, year = m.groups()
            months = {
                "january": "1", "february": "2", "march": "3", "april": "4",
                "may": "5", "june": "6", "july": "7", "august": "8",
                "september": "9", "october": "10", "november": "11", "december": "12",
            }
            month_num = months.get(month_name.lower())
            if month_num:
                return f"MONTH(order_date) = {month_num} AND YEAR(order_date) = {year}"

        # last week
        if re.search(r"\blast\s+week\b", q):
            return "order_date >= DATE_SUB(CURRENT_DATE, INTERVAL 7 DAY)"

        # this week
        if re.search(r"\bthis\s+week\b", q):
            return "order_date >= DATE_TRUNC('week', CURRENT_DATE)"

        return None

    def _extract_strings(self, question: str) -> List[str]:
        """Extract string literals like 'Delhi', 'Alice', 'USA'."""
        # Remove common SQL keywords and keep quoted/important phrases
        # Simple heuristic: find capitalized phrases not in stop words
        stop_words = {
            "show", "list", "find", "get", "which", "who", "where", "in",
            "from", "between", "last", "this", "previous", "next", "over",
            "above", "below", "top", "bottom", "highest", "lowest"
        }

        # Remove punctuation and split, keep words that look like strings
        tokens = re.findall(r"\b[A-Z][a-z]+(?:\s[A-Z][a-z]+)*\b", question)
        strings = [t for t in tokens if t.lower() not in stop_words]
        return strings

    def parse(self, question: str) -> Intent:
        """Parse a natural language question into an Intent dataclass.

        This is the core rule-based parser. It extracts action, tables, columns,
        filters, group_by, order_by, limit, aggregations, and date_range.
        """
        question_lower = question.lower()
        intent = Intent(raw_question=question)
        numbers = self._extract_numbers(question)
        date_filter = self._extract_dates(question)
        strings = self._extract_strings(question)

        # ------------------------------------------------------------------
        # 1. Detect action
        # ------------------------------------------------------------------
        action = "select"  # default
        if any(re.search(rf"\b{kw}\b", question_lower) for kw in ACTION_KEYWORDS):
            if any(re.search(rf"\b{kw}\b", question_lower) for kw in AGGREGATION_KEYWORDS):
                # Check which aggregation dominates
                agg_count = sum(1 for kw in AGGREGATION_KEYWORDS if re.search(rf"\b{kw}\b", question_lower))
                rank_count = sum(1 for kw in RANK_KEYWORDS if re.search(rf"\b{kw}\b", question_lower))
                if agg_count >= rank_count:
                    action = "aggregate"
                elif rank_count > agg_count:
                    action = "rank"
                else:
                    action = "select"
            elif any(re.search(rf"\b{kw}\b", question_lower) for kw in RANK_KEYWORDS):
                action = "rank"
            else:
                action = "select"
        elif any(re.search(rf"\b{kw}\b", question_lower) for kw in RANK_KEYWORDS):
            action = "rank"
        elif any(re.search(rf"\b{kw}\b", question_lower) for kw in AGGREGATION_KEYWORDS):
            action = "aggregate"
        else:
            action = "select"

        intent.action = action
        logger.debug(f"Detected action: {action}")

        # ------------------------------------------------------------------
        # 2. Detect aggregations
        # ------------------------------------------------------------------
        agg_list: List[str] = []
        for kw in AGGREGATION_KEYWORDS:
            if re.search(rf"\b{kw}\b", question_lower):
                agg_list.append(AGGREGATION_KEYWORDS[kw])
        intent.aggregations = agg_list
        logger.debug(f"Detected aggregations: {agg_list}")

        # ------------------------------------------------------------------
        # 3. Detect tables via fuzzy match + keyword patterns
        # ------------------------------------------------------------------
        detected_tables: Set[str] = set()

        # Pattern: "customers", "orders", "products" etc.
        for word in question.split():
            word_clean = re.sub(r"[^\w]", "", word)
            if not word_clean:
                continue
            # Direct table match in schema
            if word_clean in self.tables:
                detected_tables.add(word_clean)
            # Fuzzy match
            else:
                match = _fuzzy_match(word_clean, self.tables, threshold=2)
                if match:
                    detected_tables.add(match)

        # Also match by keyword patterns (e.g., "revenue by city" -> cities table)
        for keyword_pattern, table_names in {
            "revenue": ["customers", "orders"],
            "order": ["orders"],
            "customer": ["customers"],
            "product": ["products"],
            "city": ["customers"],  # customers have city
        }.items():
            if re.search(rf"\b{keyword_pattern}\b", question_lower):
                for t in table_names:
                    if t in self.tables:
                        detected_tables.add(t)

        intent.tables = sorted(detected_tables)
        logger.debug(f"Detected tables: {intent.tables}")

        # ------------------------------------------------------------------
        # 4. Detect columns (fuzzy match against schema columns)
        # ------------------------------------------------------------------
        all_columns: List[str] = []
        for tbl in intent.tables:
            all_columns.extend(self.columns.get(tbl, []))

        # Extract explicit column references (simple heuristic: words matching column names)
        for word in question.split():
            word_clean = re.sub(r"[^\w]", "", word)
            if not word_clean:
                continue
            # Try fuzzy match against columns
            for tbl in intent.tables:
                matched = _fuzzy_match(word_clean, self.columns.get(tbl, []), threshold=2)
                if matched and matched not in all_columns:
                    all_columns.append(matched)

        # If no columns matched, default to common columns based on tables
        if not all_columns and intent.tables:
            # Provide sensible defaults based on known schema
            defaults = {
                "customers": ["customer_id", "name", "city", "country", "signup_date"],
                "orders": ["order_id", "customer_id", "order_date", "amount"],
                "products": ["product_id", "name", "category", "price"],
            }
            for tbl in intent.tables:
                all_columns.extend(defaults.get(tbl, []))

        intent.columns = sorted(set(all_columns))
        logger.debug(f"Detected columns: {intent.columns}")

        # ------------------------------------------------------------------
        # 5. Detect filters (WHERE conditions)
        # ------------------------------------------------------------------
        filters: List[str] = []

        # Date range filter
        if date_filter:
            filters.append(date_filter)
            intent.date_range = date_filter

        # String literal filters (e.g., "from Delhi", "named Alice")
        for s in strings:
            # Heuristic: if string appears near "from", "in", "where"
            if re.search(rf"\bfrom\s+{re.escape(s)}\b", question_lower):
                filters.append(f"LOWER({intent.tables[0] if intent.tables else 't'}.city) = LOWER('{s}')")
            if re.search(rf"\bin\s+{re.escape(s)}\b", question_lower):
                filters.append(f"LOWER({intent.tables[0] if intent.tables else 't'}.city) IN LOWER('{s}')")

        # Between range (e.g., "between 100 and 500")
        m = re.search(r"between\s+(\d+)\s+and\s+(\d+)", question_lower)
        if m:
            filters.append(f"amount BETWEEN {m.group(1)} AND {m.group(2)}")

        # Equal to string/in
        for s in strings:
            filters.append(f"LOWER({intent.tables[0] if intent.tables else 't'}.name) = LOWER('{s}')")

        intent.filters = filters
        logger.debug(f"Detected filters: {intent.filters}")

        # ------------------------------------------------------------------
        # 6. Detect group_by
        # ------------------------------------------------------------------
        group_by: Optional[str] = None
        for kw in GROUPBY_KEYWORDS:
            if re.search(rf"\b{kw}\b", question_lower):
                # The group_by column is often the next significant noun
                # Simple: look for a column name after "by"
                after_by = re.search(r"\bby\s+(\w+)", question_lower)
                if after_by:
                    col = after_by.group(1)
                    # Fuzzy match column
                    for tbl in intent.tables:
                        matched = _fuzzy_match(col, self.columns.get(tbl, []), threshold=1)
                        if matched:
                            group_by = matched
                else:
                    # Default: if we have aggregation and tables, pick a likely column
                    if intent.aggregations and intent.tables:
                        group_by = intent.columns[0] if intent.columns else None
                break
        intent.group_by = group_by
        logger.debug(f"Detected group_by: {group_by}")

        # ------------------------------------------------------------------
        # 7. Detect order_by
        # ------------------------------------------------------------------
        order_by: Optional[str] = None
        # Patterns: "order by name desc", "order by amount asc"
        m = re.search(r"\border\s+by\s+(\w+)\s*(desc|asc)?\b", question_lower)
        if m:
            col = m.group(1)
            direction = m.group(2) or "desc"
            # Fuzzy match column
            for tbl in intent.tables:
                matched = _fuzzy_match(col, self.columns.get(tbl, []), threshold=1)
                if matched:
                    order_by = f"{matched} {direction}"
        intent.order_by = order_by
        logger.debug(f"Detected order_by: {order_by}")

        # ------------------------------------------------------------------
        # 8. Detect limit / top-N
        # ------------------------------------------------------------------
        limit_val: Optional[int] = None
        if "top" in question_lower or "highest" in question_lower or "lowest" in question_lower:
            top_n = numbers.get("top_n")
            if top_n:
                limit_val = top_n
            elif numbers.get("extreme_n"):
                limit_val = numbers["extreme_n"]
        elif numbers.get("limit_n"):
            limit_val = numbers["limit_n"]
        elif numbers.get("last_days"):
            limit_val = numbers["last_days"]

        intent.limit = limit_val
        logger.debug(f"Detected limit: {limit_val}")

        return intent