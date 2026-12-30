USE ROLE ACCOUNTADMIN;
USE DATABASE mediasure;
USE SCHEMA raw_snowpipe;

CREATE OR REPLACE PIPE mediasure.raw_snowpipe.mobile_ads_pipe
  AUTO_INGEST = TRUE

  AS
  COPY INTO mediasure.raw_snowpipe.mobile_ads (
    event_timestamp,
    ad_id,
    campaign_id,
    device_os,
    country_code,
    impressions,
    clicks,
    spend,
    _staged_file
  )
  FROM (
    SELECT
      $1::TIMESTAMP_NTZ,
      $2::VARCHAR,
      $3::VARCHAR,
      $4::VARCHAR,
      $5::VARCHAR,
      $6::NUMBER,
      $7::NUMBER,
      $8::NUMBER(12, 4),
      METADATA$FILENAME
    FROM @mediasure.raw_snowpipe.mobile_ads_s3_stage
  )
  FILE_FORMAT = (FORMAT_NAME = mediasure.raw_snowpipe.mobile_ads_csv_fmt)
  ON_ERROR = 'CONTINUE';