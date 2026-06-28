"""Reusable SQL script runner for warehouse transformations."""

from pathlib import Path

from src.loaders.snowflake import SnowflakeLoader


class SQLRunner:
    """Execute parameterized SQL files against a warehouse loader."""

    def __init__(self, loader: SnowflakeLoader, sql_dir: str | Path) -> None:
        self.loader = loader
        self.sql_dir = Path(sql_dir)

    def run(self, script_name: str) -> None:
        script_path = self.sql_dir / script_name
        if not script_path.exists():
            raise FileNotFoundError(f"SQL script not found: {script_path}")
        sql = script_path.read_text(encoding="utf-8")
        self.loader.execute_sql(sql)

    def run_all(self, script_names: list[str]) -> None:
        for script_name in script_names:
            self.run(script_name)
