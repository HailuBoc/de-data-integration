-- Stage and normalize core SQL Server source rows.
-- Snowflake note: replace json_valid/json_extract_string with TRY_PARSE_JSON and colon notation.

CREATE OR REPLACE TABLE DE_INTEGRATION.RAW.STG_CORE_NORMALIZED AS
WITH source AS (
    SELECT *
    FROM DE_INTEGRATION.RAW.STG_CORE_SALES
),
parsed AS (
    SELECT
        tx_id,
        TRY_CAST(checkout_timestamp AS TIMESTAMP) AS checkout_timestamp,
        customer_blob,
        gross_amt_usd,
        tax_amt,
        is_refunded,
        CASE
            WHEN customer_blob IS NULL OR NOT json_valid(customer_blob) THEN NULL
            ELSE TRY_CAST(json_extract_string(customer_blob, '$.id') AS BIGINT)
        END AS customer_id,
        CASE
            WHEN customer_blob IS NULL OR NOT json_valid(customer_blob) THEN NULL
            ELSE json_extract_string(customer_blob, '$.country')
        END AS customer_country,
        CASE
            WHEN sku_code IS NULL OR TRIM(sku_code) = '' THEN NULL
            ELSE regexp_replace(sku_code, '^(PROD-|SKU-)', '')
        END AS sku,
        CASE
            WHEN customer_blob IS NULL OR NOT json_valid(customer_blob) THEN 'invalid_customer_blob'
            WHEN sku_code IS NULL OR TRIM(sku_code) = '' THEN 'missing_sku'
            ELSE NULL
        END AS reject_reason
    FROM source
)
SELECT * FROM parsed;
