"""
Session-state helpers for query history.

Store in st.session_state["history"] as a list of dicts.
Each dict: {"question": str, "sql": str, "method": str, "time_ms": float}.

Provides: add_entry, get_all, clear.
"""

from typing import List, Dict, Any, Optional
import streamlit as st


def add_entry(question: str, sql: str, method: str, time_ms: float) -> None:
    """Add a query entry to the session-state history."""
    if "history" not in st.session_state:
        st.session_state["history"] = []
    entry: Dict[str, Any] = {
        "question": question,
        "sql": sql,
        "method": method,
        "time_ms": time_ms,
    }
    st.session_state["history"].append(entry)


def get_all() -> List[Dict[str, Any]]:
    """Return all history entries."""
    return st.session_state.get("history", [])


def clear() -> None:
    """Clear the query history."""
    if "history" in st.session_state:
        st.session_state["history"] = []