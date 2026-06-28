"""Snowflake loading utilities for staged source data and final fact outputs."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod

import duckdb
import pandas as pd


class SnowflakeLoader(ABC):
    """Boundary for loading staged data and running warehouse SQL."""

    @abstractmethod
    def setup_schemas(self) -> None:
        """Create warehouse schemas if they do not exist."""

    @abstractmethod
    def load_table(self, schema: str, table: str, df: pd.DataFrame) -> None:
        """Replace a staging table with extracted rows."""

    @abstractmethod
    def execute_sql(self, sql: str) -> None:
        """Execute one or more SQL statements."""

    @abstractmethod
    def fetch_table(self, schema: str, table: str) -> pd.DataFrame:
        """Read a table back into a DataFrame."""

    @abstractmethod
    def close(self) -> None:
        """Release the warehouse connection."""


class DuckDBSnowflakeLoader(SnowflakeLoader):
    """Local Snowflake-compatible loader backed by in-memory DuckDB."""

    def __init__(self, database: str = "DE_INTEGRATION") -> None:
        self.database = database
        self.conn = duckdb.connect(":memory:")

    def _adapt_sql(self, sql: str) -> str:
        return sql.replace(f"{self.database}.", "")

    def _qualified_table(self, schema: str, table: str) -> str:
        return f"{schema}.{table}"

    def setup_schemas(self) -> None:
        self.conn.execute("CREATE SCHEMA IF NOT EXISTS RAW")
        self.conn.execute("CREATE SCHEMA IF NOT EXISTS ANALYTICS")

    def load_table(self, schema: str, table: str, df: pd.DataFrame) -> None:
        qualified = self._qualified_table(schema, table)
        self.conn.register("_staging_frame", df)
        self.conn.execute(f"CREATE OR REPLACE TABLE {qualified} AS SELECT * FROM _staging_frame")
        self.conn.unregister("_staging_frame")

    def execute_sql(self, sql: str) -> None:
        adapted = self._adapt_sql(sql)
        for statement in _split_sql_statements(adapted):
            if statement.strip():
                self.conn.execute(statement)

    def fetch_table(self, schema: str, table: str) -> pd.DataFrame:
        qualified = self._qualified_table(schema, table)
        return self.conn.execute(f"SELECT * FROM {qualified}").fetchdf()

    def close(self) -> None:
        self.conn.close()


class SnowflakeConnectorLoader(SnowflakeLoader):
    """Production loader using Snowflake credentials from environment variables."""

    def __init__(self, config: dict) -> None:
        import snowflake.connector

        snowflake_cfg = config["snowflake"]
        self.database = snowflake_cfg["database"]
        self.raw_schema = snowflake_cfg["raw_schema"]
        self.analytics_schema = snowflake_cfg["analytics_schema"]
        self.conn = snowflake.connector.connect(
            account=os.environ[_env_var_name(snowflake_cfg["account"])],
            user=os.environ[_env_var_name(snowflake_cfg["user"])],
            password=os.environ[_env_var_name(snowflake_cfg["password"])],
            role=os.environ.get(_env_var_name(snowflake_cfg["role"]), None),
            warehouse=os.environ.get(_env_var_name(snowflake_cfg["warehouse"]), None),
            database=self.database,
        )
        self._cursor = self.conn.cursor()

    def setup_schemas(self) -> None:
        self._cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {self.database}.{self.raw_schema}")
        self._cursor.execute(
            f"CREATE SCHEMA IF NOT EXISTS {self.database}.{self.analytics_schema}"
        )

    def load_table(self, schema: str, table: str, df: pd.DataFrame) -> None:
        from snowflake.connector.pandas_tools import write_pandas

        write_pandas(
            self.conn,
            df,
            table_name=table,
            schema=schema,
            database=self.database,
            overwrite=True,
        )

    def execute_sql(self, sql: str) -> None:
        for statement in _split_sql_statements(sql):
            if statement.strip():
                self._cursor.execute(statement)

    def fetch_table(self, schema: str, table: str) -> pd.DataFrame:
        query = f"SELECT * FROM {self.database}.{schema}.{table}"
        return self._cursor.execute(query).fetch_pandas_all()

    def close(self) -> None:
        self._cursor.close()
        self.conn.close()


def create_loader(config: dict, use_duckdb: bool | None = None) -> SnowflakeLoader:
    """Create a loader, defaulting to DuckDB unless Snowflake env vars are set."""
    if use_duckdb is None:
        use_duckdb = not _snowflake_credentials_available(config)

    if use_duckdb:
        return DuckDBSnowflakeLoader(database=config["snowflake"]["database"])

    return SnowflakeConnectorLoader(config)


def _snowflake_credentials_available(config: dict) -> bool:
    keys = ("account", "user", "password")
    snowflake_cfg = config["snowflake"]
    for key in keys:
        value = snowflake_cfg[key]
        if not os.environ.get(_env_var_name(value)):
            return False
    return True


def _env_var_name(value: str) -> str:
    if value.startswith("${") and value.endswith("}"):
        return value[2:-1]
    return value


def _split_sql_statements(sql: str) -> list[str]:
    statements: list[str] = []
    current: list[str] = []
    for line in sql.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        current.append(line)
        if stripped.endswith(";"):
            statements.append("\n".join(current))
            current = []
    if current:
        statements.append("\n".join(current))
    return statements
