# ADR-006: Tiered Cold Storage Lifecycle

## Decision
Retain hot logs 14 days in OpenSearch, warm Zstd Parquet files days 15-90 in S3, and compliance archives in Glacier Deep Archive for 7 years.

## Impact
Reduces monthly NVMe Elasticsearch storage spend by $68,000/month.
