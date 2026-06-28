"""Tests for the sales integration pipeline."""

from __future__ import annotations

import pandas as pd
import pytest

from main import run_pipeline
from src.config import load_config
from src.extractors.exchange_rates import ExchangeRatesExtractor
from src.extractors.postgres import PostgresExtractor
from src.extractors.sqlserver import SqlServerExtractor
from src.loaders.snowflake import DuckDBSnowflakeLoader, create_loader
from src.transformers.sql_runner import SQLRunner


def _normalize_fact(df: pd.DataFrame) -> pd.DataFrame:
    normalized = df.copy()
    normalized["source_transaction_id"] = normalized["source_transaction_id"].astype(str)
    normalized["customer_id"] = normalized["customer_id"].astype("Int64")
    normalized["is_refunded"] = normalized["is_refunded"].astype(bool)
    normalized["gross_amount_usd"] = normalized["gross_amount_usd"].astype(float).round(2)
    normalized["tax_amount_usd"] = normalized["tax_amount_usd"].astype(float).round(2)
    normalized["customer_country"] = normalized["customer_country"].fillna("")
    normalized["sku"] = normalized["sku"].astype(str)
    normalized["checkout_timestamp"] = pd.to_datetime(normalized["checkout_timestamp"]).dt.strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    sort_cols = ["source_system", "source_transaction_id"]
    return normalized.sort_values(sort_cols).reset_index(drop=True)


def _normalize_rejects(df: pd.DataFrame) -> pd.DataFrame:
    normalized = df.copy()
    normalized["source_transaction_id"] = normalized["source_transaction_id"].astype(str)
    sort_cols = ["source_system", "source_transaction_id", "reject_reason"]
    return normalized.sort_values(sort_cols).reset_index(drop=True)


def _load_expected_fact(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"source_transaction_id": str})
    df["customer_id"] = df["customer_id"].astype("Int64")
    df["is_refunded"] = df["is_refunded"].map({"true": True, "false": False, True: True, False: False})
    df["customer_country"] = df["customer_country"].fillna("")
    df["sku"] = df["sku"].astype(str)
    return _normalize_fact(df)


def _load_expected_rejects(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"source_transaction_id": str})
    return _normalize_rejects(df)


@pytest.fixture
def config() -> dict:
    return load_config("config/dummy.yml")


def test_extractors_return_expected_row_counts(config: dict) -> None:
    core = SqlServerExtractor(config["paths"]["sqlserver_sales"]).extract()
    acquired = PostgresExtractor(config["paths"]["postgres_sales"]).extract()
    rates = ExchangeRatesExtractor(config["paths"]["exchange_rates"]).extract()

    assert len(core) == 6
    assert len(acquired) == 5
    assert len(rates) == 3


def test_duckdb_loader_round_trip() -> None:
    loader = DuckDBSnowflakeLoader()
    loader.setup_schemas()
    frame = pd.DataFrame({"currency": ["USD"], "rate_to_usd": [1.0]})
    loader.load_table("RAW", "STG_EXCHANGE_RATES", frame)
    result = loader.fetch_table("RAW", "STG_EXCHANGE_RATES")
    loader.close()
    assert len(result) == 1


def test_sql_runner_executes_script(config: dict) -> None:
    loader = create_loader(config, use_duckdb=True)
    loader.setup_schemas()
    loader.load_table(
        "RAW",
        "STG_CORE_SALES",
        SqlServerExtractor(config["paths"]["sqlserver_sales"]).extract(),
    )
    SQLRunner(loader, sql_dir="src/sql").run("staging_core.sql")
    normalized = loader.fetch_table("RAW", "STG_CORE_NORMALIZED")
    loader.close()
    assert len(normalized) == 6


def test_pipeline_matches_expected_outputs(config: dict) -> None:
    fact_df, rejects_df = run_pipeline(use_duckdb=True)

    expected_fact = _load_expected_fact(config["paths"]["expected_sales_fact"])
    expected_rejects = _load_expected_rejects(config["paths"]["expected_rejects"])

    pd.testing.assert_frame_equal(
        _normalize_fact(fact_df),
        expected_fact,
        check_dtype=False,
    )
    pd.testing.assert_frame_equal(
        _normalize_rejects(rejects_df),
        expected_rejects,
        check_dtype=False,
    )
