import re
from typing import List, Dict, Any
from sqlalchemy import inspect as sa_inspect, text, MetaData, Table


def extract_schema(engine) -> str:
    """Extract schema string formatted for LLM/parser, with tables, columns, types, PK/FK.

    Returns a multi-line string describing all tables, their columns,
    data types, and primary/foreign key relationships.
    """
    insp = sa_inspect(engine)
    metadata = MetaData()
    tables_info: List[str] = []

    for table_name in insp.get_table_names():
        columns: List[Dict[str, Any]] = []
        fks: List[Dict[str, Any]] = []

        # Get columns
        for col in insp.get_columns(table_name):
            col_def = f"{col['name']} ({col['type']})"
            if col.get('primary_key'):
                col_def += " PK"
            columns.append(col_def)

        # Get foreign keys
        for fk in insp.get_foreign_keys(table_name):
            fk_info = {
                "constrained_cols": fk["constrained_columns"],
                "referred_table": fk["referred_table"],
                "referred_cols": fk["referred_columns"],
            }
            fks.append(fk_info)

        # Build table info string
        col_section = ", ".join(columns) if columns else "(no columns)"
        fk_section = (
            f"FK: {fks}" if fks else ""
        )
        tables_info.append(
            f"Table: {table_name}\n"
            f"  Columns: {col_section}\n"
            f"  Foreign Keys: {fk_section}"
        )

    return "\n\n".join(tables_info)


def format_for_prompt(engine) -> str:
    """Return schema formatted as a concise prompt-friendly string.

    Format: "table1(col1 type1, col2 type2), table2(col3 type3, ...)"
    """
    insp = sa_inspect(engine)
    parts = []
    for table_name in insp.get_table_names():
        cols = []
        for col in insp.get_columns(table_name):
            cols.append(f"{col['name']} ({col['type']})")
        if cols:
            parts.append(f"{table_name}({', '.join(cols)})")
    return ", ".join(parts)


def extract_pk_fk(engine) -> Dict[str, Dict[str, List[str]]]:
    """Extract primary key and foreign key mapping.

    Returns: {
        "table_name": {
            "primary_key": ["col1", "col2"],
            "foreign_keys": {
                "col1": ["referred_table", "referred_col"],
            }
        }
    }
    """
    insp = sa_inspect(engine)
    pk_fk: Dict[str, Dict[str, List[str]]] = {}

    for table_name in insp.get_table_names():
        pk_fk[table_name] = {"primary_key": [], "foreign_keys": {}}

        # Primary keys
        for col in insp.get_columns(table_name):
            if col.get("primary_key"):
                pk_fk[table_name]["primary_key"].append(col["name"])

        # Foreign keys
        for fk in insp.get_foreign_keys(table_name):
            for i, constrained_col in enumerate(fk["constrained_columns"]):
                referred_table = fk["referred_table"]
                referred_col = fk["referred_columns"][i]
                pk_fk[table_name]["foreign_keys"][constrained_col] = [
                    referred_table,
                    referred_col,
                ]

    return pk_fk