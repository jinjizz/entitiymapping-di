"""PropDocs pipeline: sync → read documents → match to properties → quality gate → catalogue.

Every 15 minutes, unless the console says otherwise.

Each task is one engine job. Airflow adds the schedule, retries, run history, and a failed quality gate that
stops the run where everyone can see it; the engine workers do the work and scale on their own.
"""

from datetime import datetime, timedelta

from airflow.sdk import dag, task
from propdocs_client import run_stage
from propdocs_schedules import pipeline_schedule

DEFAULTS = {"owner": "propdocs", "retries": 2, "retry_delay": timedelta(minutes=1)}


@dag(
    dag_id="propdocs_pipeline",
    description="Connect sources, understand documents, match them to properties, check quality",
    schedule=pipeline_schedule(),
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULTS,
    tags=["propdocs", "entity-resolution"],
    doc_md=__doc__,
)
def propdocs_pipeline() -> None:
    @task(task_id="sync_and_read_documents")
    def ingest() -> dict:
        """Find new, changed and deleted files in every source; extract text and document type."""
        return run_stage("INGEST")

    @task(task_id="match_to_properties")
    def resolve() -> dict:
        """Score candidates, auto-accept confident matches, send the rest to review, flag conflicts."""
        return run_stage("RESOLVE")

    @task(task_id="quality_gate", retries=0)
    def quality() -> dict:
        """Blocking checks (publication rule, single owner) fail the run; warnings are reported."""
        return run_stage("QUALITY")

    @task(task_id="publish_metadata")
    def catalog() -> dict:
        """Upsert datasets, schemas, owners, glossary terms and lineage into the data catalogue (DataHub)."""
        return run_stage("CATALOG")

    ingest() >> resolve() >> quality() >> catalog()


propdocs_pipeline()
