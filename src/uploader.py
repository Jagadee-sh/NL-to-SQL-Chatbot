"""
CSV Upload Handler.

Reads an uploaded CSV file via pandas, sanitizes column names,
registers it as a temporary SQLite table, and returns the table name
so the user can query it via NL-to-SQL.

Sanitization: lowercase column names, replace spaces with underscores.
Table name format: upload_<name>_<timestamp>
"""

import os
import re
import time
import pandas as pd

from .database import DatabaseManager


def handle_csv_upload(uploaded_file, db_manager: DatabaseManager) -> Optional[str]:
    """Handle CSV upload: read, sanitize, register as SQLite table.

    Args:
        uploaded_file: Streamlit uploaded_file object.
        db_manager: DatabaseManager instance.

    Returns:
        Table name as string, or None if upload failed.
    """
    if uploaded_file is None:
        return None

    try:
        # Read CSV via pandas
        df = pd.read_csv(uploaded_file)

        # Sanitize column names: lowercase, replace spaces/ special chars with underscore
        df.columns = [
            re.sub(r"[^\w]", "_", c).lower() for c in df.columns
        ]

        # Generate table name: upload_<original_name>_<timestamp>
        original_name = getattr(uploaded_file, "name", "csv")
        # Remove extension and sanitize
        base_name = os.path.splitext(os.path.basename(original_name))[0]
        base_name = re.sub(r"[^\w]", "_", base_name)
        timestamp = int(time.time())
        table_name = f"upload_{base_name}_{timestamp}"

        # Register in SQLite as a temporary table
        registered_name = db_manager.register_uploaded_table(df, base_name)

        # Also register with our custom name (in case register uses id-based naming)
        # Ensure the table name we want is what's in the DB
        engine = db_manager.get_engine()
        from sqlalchemy import text
        with engine.connect() as conn:
            # Check if table already exists and drop if needed
            try:
                conn.execute(text(f"DROP TABLE IF EXISTS {table_name}"))
                conn.commit()
            except Exception:
                pass
            # Rename the uploaded table to our desired name
            try:
                conn.execute(
                    text(f"ALTER TABLE {registered_name} RENAME TO {table_name}")
                )
                conn.commit()
            except Exception:
                # If rename fails, just use the registered name
                table_name = registered_name

        logger = __import__("logging").getLogger("nl2sql.uploader")
        logger.info(f"Uploaded CSV registered as table: {table_name}")
        return table_name

    except Exception as e:
        import logging
        logger = logging.getLogger("nl2sql.uploader")
        logger.error(f"CSV upload failed: {e}")
        st.error(f"Failed to upload CSV: {e}")
        return None