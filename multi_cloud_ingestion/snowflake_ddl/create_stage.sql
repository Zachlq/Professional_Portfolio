USE ROLE ACCOUNTADMIN;
USE DATABASE mediasure;
USE SCHEMA raw_snowpipe;

-- 1. CSV file format (adjust delimiters/headers/null handling to match your files)
CREATE OR REPLACE FILE FORMAT mobile_ads_csv_fmt
  TYPE = CSV
  FIELD_DELIMITER = ','
  SKIP_HEADER = 1
  FIELD_OPTIONALLY_ENCLOSED_BY = '"'
  NULL_IF = ('NULL', 'null', '')
  EMPTY_FIELD_AS_NULL = TRUE;

-- 2. External stage (replace with your storage integration and S3 bucket/prefix)
CREATE OR REPLACE STAGE mobile_ads_s3_stage
  URL = 's3://<your-bucket-name>/mobile_ads/'
  STORAGE_INTEGRATION = <your_s3_storage_integration>
  FILE_FORMAT = mobile_ads_csv_fmt;