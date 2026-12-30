from datetime import datetime, timedelta

from airflow import DAG
from airflow.models.baseoperator import chain
from airflow.operators.empty import EmptyOperator
from airflow.providers.cncf.kubernetes.operators.pod import KubernetesPodOperator
from airflow.providers.google.cloud.operators.bigquery import BigQueryTableExistenceSensor
from airflow.utils.task_group import TaskGroup
from airflow.utils.trigger_rule import TriggerRule
from kubernetes.client import models as k8s

BQ_PROJECT = "analytics-prod"
BQ_DATASET = "mediasure_raw"
BQ_LOCATION = "US"

TABLES = [
    "mobile_ads",
    "display_ads",
    "video_ads",
    "shortform_ads",
]

S3_BUCKETS = "portfolio-ingest-landing,portfolio-ingest-archive"
S3_BASE_PREFIX = "mediasure"

BQ_TO_S3_IMAGE = "ghcr.io/your-org/bq-to-s3:latest"
NAMESPACE = "data-pipelines"

default_args = {
    "owner": "data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=3),
}

with DAG(
    dag_id="bq_to_s3_gke",
    start_date=datetime(2026, 12, 1),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["portfolio", "gke", "bigquery", "s3", "snowpipe"],
) as dag:
    start = EmptyOperator(task_id="start")
    end = EmptyOperator(
        task_id="end",
        trigger_rule=TriggerRule.NONE_FAILED_MIN_ONE_SUCCESS,
    )

    for table in TABLES:
        slug = table.replace("_", "-")
        sql = f"""
            WITH deduped AS (
                SELECT
                    *,
                    ROW_NUMBER() OVER (
                        PARTITION BY ad_id, DATE(event_ts)
                        ORDER BY event_ts DESC
                    ) AS row_num
                FROM `{BQ_PROJECT}.{BQ_DATASET}.{table}`
                WHERE DATE(event_ts) = DATE('{{{{ ds }}}}')
            )
            SELECT * EXCEPT (row_num)
            FROM deduped
            WHERE row_num = 1
        """.strip()

        with TaskGroup(group_id=f"branch_{table}") as branch:
            check_table = BigQueryTableExistenceSensor(
                task_id="check_table_exists",
                project_id=BQ_PROJECT,
                dataset_id=BQ_DATASET,
                table_id=table,
                gcp_conn_id="google_cloud_default",
                poke_interval=30,
                timeout=60,
                mode="reschedule",
                soft_fail=True,
            )

            extract_and_upload_s3 = KubernetesPodOperator(
                task_id="extract_and_upload_s3",
                name=f"bq-to-s3-{slug}",
                namespace=NAMESPACE,
                image=BQ_TO_S3_IMAGE,
                cmds=["python", "/app/run.py"],
                env_vars={
                    "BQ_PROJECT": BQ_PROJECT,
                    "BQ_DATASET": BQ_DATASET,
                    "BQ_TABLE": table,
                    "BQ_LOCATION": BQ_LOCATION,
                    "BQ_QUERY": sql,
                    "EXECUTION_DATE": "{{ ds }}",
                    "FILE_NAME": f"{table}_{{{{ ds }}}}.csv",
                    "S3_PREFIX": f"{S3_BASE_PREFIX}/{table}",
                    "S3_BUCKETS": S3_BUCKETS,
                },
                service_account_name="bq-to-s3-ksa",
                container_resources=k8s.V1ResourceRequirements(
                    requests={"cpu": "500m", "memory": "1Gi"},
                    limits={"cpu": "2", "memory": "4Gi"},
                ),
                get_logs=True,
                on_finish_action="delete_pod",
                in_cluster=True,
            )

            chain(check_table, extract_and_upload_s3)

        chain(start, branch, end)