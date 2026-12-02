"""
Auto Chart Visualizer for Streamlit.

Given a pandas DataFrame, renders the appropriate Streamlit chart:
- 2 columns (string + numeric) → st.bar_chart
- Datetime + numeric → st.line_chart
- Otherwise → nothing (no chart shown)

Also attaches a download button for the CSV.
"""

import streamlit as st
import pandas as pd
from typing import Any


def auto_chart(df: pd.DataFrame) -> None:
    """Auto-detect chart type and render in Streamlit.

    Logic:
    - If DataFrame has exactly 2 columns and one is string-like (object dtype)
      and the other is numeric → st.bar_chart.
    - If any column has datetime dtype and another is numeric → st.line_chart.
    - Otherwise → no chart rendered.
    Always shows a Download CSV button.
    """
    if df is None or df.empty:
        st.info("No data to chart.")
        return

    # Ensure we have a DataFrame
    if not isinstance(df, pd.DataFrame):
        try:
            df = pd.DataFrame(df)
        except Exception:
            st.error("Could not convert data to DataFrame.")
            return

    # Remove rows with all NaN
    df = df.dropna(how="all")

    if df.empty:
        st.info("No valid data after cleaning.")
        return

    n_cols = len(df.columns)

    # --- Case: 2 columns (string + numeric) → bar chart ---
    if n_cols == 2:
        col_types = [df[c].dtype for c in df.columns]
        # Check if one is string/object and other is numeric
        is_obj = any(t == "object" or hasattr(t, '__name__') and t == 'object' for t in col_types)
        is_num = any(
            str(t).startswith(('int', 'float', 'int64', 'float64'))
            for t in col_types
        )
        if is_obj and is_num:
            # Identify x (string) and y (numeric)
            str_col = None
            num_col = None
            for c in df.columns:
                if df[c].dtype == "object" or (hasattr(df[c].dtype, 'name') and df[c].dtype.name == 'object'):
                    str_col = c
                else:
                    num_col = c
            if str_col and num_col:
                st.bar_chart(df.set_index(str_col)[num_col])
                # Download button
                st.download_button(
                    label="Download CSV",
                    data=df.to_csv(index=False),
                    file_name="query_results.csv",
                    mime="text/csv",
                )
                return

    # --- Case: Datetime + numeric → line chart ---
    # Find datetime columns
    datetime_cols = [c for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c])]
    numeric_cols = [c for c in df.columns
                    if str(df[c].dtype).startswith(('int', 'float', 'int64', 'float64'))]

    if datetime_cols and numeric_cols:
        dt_col = datetime_cols[0]
        num_col = numeric_cols[0]
        st.line_chart(df.set_index(dt_col)[num_col])
        # Download button
        st.download_button(
            label="Download CSV",
            data=df.to_csv(index=False),
            file_name="query_results.csv",
            mime="text/csv",
        )
        return

    # --- No auto chart applicable ---
    # Still show download button for any DataFrame
    st.download_button(
        label="Download CSV",
        data=df.to_csv(index=False),
        file_name="query_results.csv",
        mime="text/csv",
    )