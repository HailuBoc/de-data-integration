-- Stage and normalize acquired PostgreSQL source rows.
-- Snowflake note: replace TRY_STRPTIME with TRY_TO_TIMESTAMP and explicit format strings.

CREATE OR REPLACE TABLE DE_INTEGRATION.RAW.STG_ACQUIRED_NORMALIZED AS
WITH source AS (
    SELECT *
    FROM DE_INTEGRATION.RAW.STG_ACQUIRED_SALES
    WHERE order_status = 'COMPLETED'
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (PARTITION BY id ORDER BY sale_date) AS duplicate_rank
    FROM source
),
enriched AS (
    SELECT
        r.id,
        COALESCE(
            TRY_STRPTIME(r.sale_date, '%d/%m/%Y %H:%M:%S'),
            TRY_STRPTIME(r.sale_date, '%Y/%m/%d %H:%M:%S')
        ) AS checkout_timestamp,
        r.customer_id,
        CASE
            WHEN r.product_sku IS NULL OR TRIM(r.product_sku) = '' THEN NULL
            ELSE regexp_replace(r.product_sku, '^(PROD-|SKU-)', '')
        END AS sku,
        r.total_price,
        r.currency,
        e.rate_to_usd,
        CASE
            WHEN e.rate_to_usd IS NULL THEN NULL
            ELSE ROUND(r.total_price * e.rate_to_usd, 2)
        END AS gross_amount_usd,
        CASE
            WHEN r.duplicate_rank > 1 THEN 'duplicate_source_transaction'
            WHEN e.rate_to_usd IS NULL THEN 'unknown_currency'
            WHEN r.product_sku IS NULL OR TRIM(r.product_sku) = '' THEN 'missing_sku'
            ELSE NULL
        END AS reject_reason
    FROM ranked r
    LEFT JOIN DE_INTEGRATION.RAW.STG_EXCHANGE_RATES e
        ON UPPER(r.currency) = UPPER(e.currency)
)
SELECT * FROM enriched;
