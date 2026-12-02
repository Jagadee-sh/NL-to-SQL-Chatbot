"""
NL-to-SQL Chatbot — Streamlit UI.

Features:
- Rule-based NL→SQL pipeline (primary).
- Local model fallback (google/flan-t5-base) when enabled.
- Multiple data sources: synthetic demo, Chinook public DB, CSV upload.
- Query history, validation, auto-charting, SQL explanation, CSV download.
- Fully offline — no paid APIs.
"""

import os
import sys
import time
import traceback
from pathlib import Path

import streamlit as st
import pandas as pd

# ---------------------------------------------------------------------------
# Project setup: add root to path & ensure data DB exists
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import settings, load_dotenv  # noqa: E402 (after sys.path)
from src.database import DatabaseManager
from src.schema_extractor import extract_schema, format_for_prompt
from src.nl2sql import convert, convert_and_execute
from src.validator import validate
from src.executor import execute_safely
from src.visualizer import auto_chart
from src.explainer import explain_sql  # noqa: F401 (import for side-effect check, but we call it)
from src.history import add_entry, get_all, clear
from src.uploader import handle_csv_upload

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# ---------------------------------------------------------------------------
# Bootstrapping: create synthetic DB if not exists, download Chinook if chosen
# ---------------------------------------------------------------------------
DB_PATH = settings.db_path

# Synthetic demo: create company.db on first load
if not os.path.exists(DB_PATH):
    try:
        from data.seed import main as seed_main
        seed_main()
    except Exception as e:
        st.warning(f"Could not auto-create synthetic DB: {e}")

# Data source tracking in session state
if "data_source" not in st.session_state:
    st.session_state["data_source"] = "synthetic"
if "db_manager" not in st.session_state:
    st.session_state["db_manager"] = DatabaseManager(db_url=f"sqlite://{DB_PATH}")

db_manager: DatabaseManager = st.session_state["db_manager"]

# Chinook download helper
def ensure_chinook_db():
    """Download Chinook DB if user selects it and it doesn't exist."""
    chinook_path = os.path.join(PROJECT_ROOT, "data", "chinook.db")
    if not os.path.exists(chinook_path):
        try:
            from data.download_chinook import download_chinook
            download_chinook(local_path=chinook_path)
        except Exception as e:
            st.error(
                f"Could not download Chinook DB (offline?). "
                f"Falling back to synthetic demo. Error: {e}"
            )
            st.session_state["data_source"] = "synthetic"


# ---------------------------------------------------------------------------
# Streamlit Page Configuration
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="NL-to-SQL Chatbot",
    page_icon="💬",
    layout="centered",
    initial_sidebar="auto",
)

st.title("💬 NL-to-SQL Chatbot")
st.caption("Rule-based + local model fallback • 100% offline • No API keys")

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("⚙️ Settings")
    
    st.title("NL-to-SQL Chatbot")
    st.markdown("---")
    
    # Data source selection
    st.subheader("Data Source")
    data_source = st.radio(
        "Choose a data source:",
        ["Synthetic demo", "Chinook public", "Upload CSV"],
        index=[
            "Synthetic demo", "Chinook public", "Upload CSV"
        ].index(st.session_state.get("data_source", "Synthetic demo")),
        key="data_source_radio",
    )
    
    # Update data source
    if data_source != st.session_state.get("data_source", "synthetic"):
        st.session_state["data_source"] = data_source
    
    if data_source == "Synthetic demo":
        # Ensure synthetic DB exists
        if not os.path.exists(DB_PATH):
            with st.spinner("Creating synthetic database..."):
                try:
                    from data.seed import main as seed_main
                    seed_main()
                    st.success("Synthetic database ready.")
                except Exception as e:
                    st.error(f"Failed to create synthetic DB: {e}")
        db_manager = DatabaseManager(db_url=f"sqlite://{DB_PATH}")
        st.session_state["db_manager"] = db_manager
        
    elif data_source == "Chinook public":
        ensure_chinook_db()
        chinook_path = os.path.join(PROJECT_ROOT, "data", "chinook.db")
        if os.path.exists(chinook_path):
            db_manager = DatabaseManager(db_url=f"sqlite://{chinook_path}")
            st.session_state["db_manager"] = db_manager
            st.success("Chinook database loaded.")
        else:
            st.info("Chinook DB not available — showing synthetic demo instead.")
            st.session_state["data_source"] = "synthetic"
            db_manager = DatabaseManager(db_url=f"sqlite://{DB_PATH}")
            st.session_state["db_manager"] = db_manager
    
    elif data_source == "Upload CSV":
        st.write("Upload a CSV file to query:")
        uploaded_file = st.file_uploader("Choose a CSV file", type=["csv"])
        if uploaded_file is not None:
            table_name = handle_csv_upload(uploaded_file, db_manager)
            if table_name:
                st.success(f"Table '{table_name}' registered successfully!")
                # Add to available tables
                current_tables = db_manager.list_tables()
                if table_name not in current_tables:
                    # Ensure it's registered
                    pass
    
    st.divider()
    
    # Show schema expander
    st.expander("📊 Show schema").write(
        extract_schema(db_manager.get_engine())
        if st.checkbox("Show schema", value=False)
        else ""
    )
    
    # Local model fallback toggle
    use_local_fallback = st.checkbox(
        "🤖 Use local model fallback (slower, better recall)",
        value=bool(settings.USE_LOCAL_MODEL_FALLBACK),
        help="If rule-based parser misses, fall back to google/flan-t5-base",
    )
    
    # Row limit slider
    max_rows = st.slider(
        "Max rows to return:",
        min_value=100,
        max_value=5000,
        value=int(settings.MAX_ROWS),
        step=100,
    )
    
    st.divider()
    
    # History section
    st.subheader("📜 Query History")
    if st.checkbox("Show history", value=False):
        history = get_all()
        if history:
            for i, entry in enumerate(reversed(history)):
                with st.expander(f"Q: {entry['question'][:50]}..."):
                    st.write(f"**Question:** {entry['question']}")
                    st.code(entry['sql'], language="sql")
                    st.caption(f"Method: {entry['method']} | Time: {entry['time_ms']:.1f}ms")
        else:
            st.info("No queries in history.")
    
    if st.button("Clear history"):
        clear()
        st.rerun()
    
    st.divider()
    
    # Evaluation
    if st.button("📊 Run evaluation"):
        try:
            from scripts.evaluate import run_evaluation
            with st.spinner("Running evaluation against gold set..."):
                report = run_evaluation()
                st.success(
                    f"Evaluation complete: {report['accuracy_percent']}% accuracy, "
                    f"avg latency {report['average_latency_ms']}ms"
                )
                # Show summary table
                if report["per_query_results"]:
                    df_report = pd.DataFrame(report["per_query_results"])
                    st.dataframe(df_report[["question", "method", "latency_ms", "result_match"]])
        except Exception as e:
            st.error(f"Evaluation failed: {e}")
            traceback.print_exc()

# ---------------------------------------------------------------------------
# Main area: chat input
# ---------------------------------------------------------------------------
# Chat input at the bottom
user_question = st.chat_input("Ask a question in plain English…")

if user_question:
    # Display user message
    with st.chat_message("user"):
        st.markdown(user_question)
    
    # Show spinner while thinking
    with st.spinner("Thinking…"):
        try:
            # Convert NL question to SQL
            sql, method = convert(
                user_question,
                "",  # schema passed empty; extractor will use default
                db_manager,
                use_fallback=use_local_fallback,
            )
            
            # Validate SQL
            is_valid, validation_reason = validate(sql) if sql else (False, "No SQL generated")
            
            # Display SQL code
            with st.chat_message("assistant"):
                st.code(sql or "", language="sql")
                if sql:
                    st.caption(f"Method: {method}")
                    if is_valid:
                        st.success("✅ Valid SQL")
                    else:
                        st.error(f"❌ Invalid SQL: {validation_reason}")
                
                # Execute if valid
                if sql and is_valid:
                    columns, rows, elapsed_ms = execute_safely(
                        sql, db_manager, max_rows=max_rows
                    )
                    
                    # Show results
                    if rows is not None:
                        df = pd.DataFrame(rows, columns=columns) if columns else pd.DataFrame(rows)
                        st.dataframe(df)
                        
                        # Auto chart
                        auto_chart(df)
                        
                        # Download CSV
                        st.download_button(
                            label="Download CSV",
                            data=df.to_csv(index=False),
                            file_name="query_results.csv",
                            mime="text/csv",
                        )
                        
                        # Execution caption
                        st.caption(
                            f"Execution time: {elapsed_ms:.1f}ms | Rows returned: {len(rows)}"
                        )
                        
                        # Explain SQL button
                        if st.button("💡 Explain this SQL"):
                            explanation = explain_sql(sql)
                            st.info(explanation)
                    else:
                        st.info("Query executed but returned no results.")
                    
                    # Append to history
                    add_entry(user_question, sql, method, elapsed_ms)
                elif sql and not is_valid:
                    st.error(f"SQL failed validation: {validation_reason}")
                else:
                    st.error(f"Could not generate SQL. Method: {method}")
                    if sql:
                        st.code(sql)
            
        except Exception as e:
            st.error(f"An error occurred: {str(e)}")
            # Don't add to history on error
    
    # Rerun to update UI
    st.rerun()

# ---------------------------------------------------------------------------
# Auto-run evaluation on first load (optional)
# ---------------------------------------------------------------------------
# Uncomment if you want auto-evaluation on first load
# if st.session_state.get("evaluation_run", False):
#     pass  # evaluation already triggered via sidebar

# ---------------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------------
st.divider()
st.caption(
    "NL-to-SQL Chatbot | Rule-based + local model | Offline • No API keys required"
)