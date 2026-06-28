"""Run the sales integration pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from src.config import load_config
from src.extractors.exchange_rates import ExchangeRatesExtractor
from src.extractors.postgres import PostgresExtractor
from src.extractors.sqlserver import SqlServerExtractor
from src.loaders.snowflake import create_loader
from src.transformers.sql_runner import SQLRunner

SQL_SCRIPTS = ("staging_core.sql", "staging_acquired.sql", "warehouse_merge.sql")


def run_pipeline(
    config_path: str | Path = "config/dummy.yml",
    use_duckdb: bool | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    config = load_config(config_path)
    loader = create_loader(config, use_duckdb=use_duckdb)

    try:
        loader.setup_schemas()

        core_sales = SqlServerExtractor(config["paths"]["sqlserver_sales"]).extract()
        acquired_sales = PostgresExtractor(config["paths"]["postgres_sales"]).extract()
        exchange_rates = ExchangeRatesExtractor(config["paths"]["exchange_rates"]).extract()

        loader.load_table("RAW", "STG_CORE_SALES", core_sales)
        loader.load_table("RAW", "STG_ACQUIRED_SALES", acquired_sales)
        loader.load_table("RAW", "STG_EXCHANGE_RATES", exchange_rates)

        runner = SQLRunner(loader, sql_dir=Path(__file__).parent / "src" / "sql")
        runner.run_all(list(SQL_SCRIPTS))

        return (
            loader.fetch_table("ANALYTICS", "SALES_FACT"),
            loader.fetch_table("ANALYTICS", "SALES_REJECTS"),
        )
    finally:
        loader.close()


def _print_summary(fact_df: pd.DataFrame, rejects_df: pd.DataFrame) -> None:
    print(f"Loaded {len(fact_df)} fact rows and {len(rejects_df)} rejected rows.")
    print("\nSALES_FACT preview:")
    print(fact_df.to_string(index=False))
    print("\nSALES_REJECTS preview:")
    print(rejects_df.to_string(index=False))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the sales integration pipeline.")
    parser.add_argument(
        "--config",
        default="config/dummy.yml",
        help="Path to pipeline configuration file.",
    )
    parser.add_argument(
        "--use-duckdb",
        action="store_true",
        help="Force the local DuckDB warehouse boundary.",
    )
    args = parser.parse_args()

    fact_df, rejects_df = run_pipeline(
        config_path=args.config,
        use_duckdb=True if args.use_duckdb else None,
    )
    _print_summary(fact_df, rejects_df)


if __name__ == "__main__":
    main()
