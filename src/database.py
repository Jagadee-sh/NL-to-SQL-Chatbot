import sqlite3
from typing import Any, List, Tuple, Optional, Dict

from sqlalchemy import create_engine, text, inspect as sa_inspect, event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from .config import settings


class DatabaseManager:
    """Database manager using SQLAlchemy 2.x for SQLite (extensible via DATABASE_URL)."""

    def __init__(self, db_url: str | None = None):
        self._db_url = db_url or settings.DATABASE_URL
        self._engine: Optional[Engine] = None
        self._connect()

    def _connect(self) -> None:
        try:
            self._engine = create_engine(self._db_url, echo=False, future=True)
            # Test connection
            with self._engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info(f"Database connected: {self._db_url}")
        except SQLAlchemyError as e:
            logger.error(f"Database connection failed: {e}")
            raise

    def get_engine(self) -> Engine:
        """Return the SQLAlchemy engine."""
        if self._engine is None:
            self._connect()
        return self._engine

    def execute(self, sql: str) -> Tuple[List[str], List[Tuple[Any, ...]]]:
        """Execute a SQL query and return (columns, rows)."""
        engine = self.get_engine()
        try:
            with engine.connect() as conn:
                with conn.begin():
                    result = conn.execute(text(sql))
                    columns = result.keys() if result.keys() else []
                    rows = result.fetchall()
            logger.info(f"Executed SQL: {sql[:100]}... rows: {len(rows)}")
            return columns, list(rows)
        except SQLAlchemyError as e:
            logger.error(f"SQL execution error: {e}")
            raise

    def list_tables(self) -> List[str]:
        """Return list of table names in the database."""
        engine = self.get_engine()
        insp = sa_inspect(engine)
        return insp.get_table_names()

    def register_uploaded_table(self, df, name: str) -> str:
        """Register a pandas DataFrame as a temporary SQLite table.

        Returns the table name used in SQLite.
        """
        engine = self.get_engine()
        table_name = f"upload_{name}_{id(df)}"
        df.to_sql(table_name, self._engine, if_exists="replace", index=False)
        logger.info(f"Registered uploaded table: {table_name}")
        return table_name

    def close(self) -> None:
        """Dispose of the engine."""
        if self._engine:
            self._engine.dispose()
            self._engine = None
            logger.info("Database connection closed.")