-- Merge staged rows into final Snowflake fact and reject tables.

CREATE OR REPLACE TABLE DE_INTEGRATION.ANALYTICS.SALES_FACT AS
SELECT
    'core' AS source_system,
    CAST(tx_id AS VARCHAR) AS source_transaction_id,
    'core:' || CAST(tx_id AS VARCHAR) AS warehouse_transaction_id,
    checkout_timestamp,
    customer_id,
    customer_country,
    sku,
    CAST(gross_amt_usd AS DECIMAL(18, 2)) AS gross_amount_usd,
    CAST(tax_amt AS DECIMAL(18, 2)) AS tax_amount_usd,
    CASE WHEN is_refunded = 1 THEN TRUE ELSE FALSE END AS is_refunded
FROM DE_INTEGRATION.RAW.STG_CORE_NORMALIZED
WHERE reject_reason IS NULL

UNION ALL

SELECT
    'acquired' AS source_system,
    CAST(id AS VARCHAR) AS source_transaction_id,
    'acquired:' || CAST(id AS VARCHAR) AS warehouse_transaction_id,
    checkout_timestamp,
    customer_id,
    NULL AS customer_country,
    sku,
    CAST(gross_amount_usd AS DECIMAL(18, 2)) AS gross_amount_usd,
    CAST(0.00 AS DECIMAL(18, 2)) AS tax_amount_usd,
    FALSE AS is_refunded
FROM DE_INTEGRATION.RAW.STG_ACQUIRED_NORMALIZED
WHERE reject_reason IS NULL;

CREATE OR REPLACE TABLE DE_INTEGRATION.ANALYTICS.SALES_REJECTS AS
SELECT
    'core' AS source_system,
    CAST(tx_id AS VARCHAR) AS source_transaction_id,
    reject_reason
FROM DE_INTEGRATION.RAW.STG_CORE_NORMALIZED
WHERE reject_reason IS NOT NULL

UNION ALL

SELECT
    'acquired' AS source_system,
    CAST(id AS VARCHAR) AS source_transaction_id,
    reject_reason
FROM DE_INTEGRATION.RAW.STG_ACQUIRED_NORMALIZED
WHERE reject_reason IS NOT NULL;
