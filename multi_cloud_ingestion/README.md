# Multi-Cloud Ingestion Production Pipeline (GCP, AWS)

## Business Problem

Mediasure is an ad tech vendor that records ad impressions/revenue for our company’s digital properties. Mediasure serves data from two sources:

- REST API
- BigQuery tables (via the BigQuery API)

While convenient, the REST API has been unreliable and has served inaccurate data in the past. Therefore, the team has decided to pursue the BigQuery option. The catch? Our enterprise database is Snowflake so this will be a true multicloud ingestion, traversing the space between the GCP and AWS ecosystems. 

## Constraints

- The current org data flow lands in S3 before being ingested into Snowflake
- Mediasure does not provide a native data_updated_at timestamp 
- Mediasure does not deduplicate; it serves snapshots in an SCD 2 format 
- In the past Mediasure has unexpectedly dropped tables 

## Solution

An Airflow DAG that moves data from one enterprise warehouse to another while implementing upstream checks to ingest only the tables that are available. This provides the following advantages.

- Built-in upstream checks for days when tables are accidentally dropped
- Concurrent runs to optimize processing; none of the Mediasure tables are dependent on other sources so they can run in parallel 
- Isolated task execution; one table not loading won’t break the entire pipeline 

## Idempotency 

Each query made to the BigQuery API must pull only the most recent data. To avoid inflating costs in the end Snowflake warehouse, the data must be deduplicated upstream before entering the org's ecosystem via AWS. 

The following measures are taken to handle recency and deduplication.

- A dt_updated column is populated with the current timestamp; data is overwritten for the new partition only
- The initial query includes a window function (filtered on ROW_NUM=1) to determine most recent data and avoid dupes 

## Diagram

![Multi-Cloud Architecture Diagram](docs/proj_1_diagram.png)

## Tradeoffs 

- CSV over JSON/Parquet for staging: Chose CSV for broad compatibility across BigQuery query result (output as dataframe) boto3 uploads, S3 lifecycle rules, and Snowflake external-stage/Snowpipe parsing

- Event-driven decoupling (Airflow ends at S3): Avoided tying up Airflow workers polling Snowflake and isolated vendor extraction from warehouse maintenance windows; accepted the loss of single-DAG end-to-end lineage which will be covered by monitoring in dbt which triggers Slack alerts

- Extract-time deduplication (ROW_NUM = 1): Kept S3 payloads lean and avoided inflating Snowflake storage/compute; accepted that raw S3 won't retain Mediasure's duplicate snapshot rows for vendor-side debugging. This avoids storing unnecessary rows in s3






