"""PropDocs learning loop, weekly: retrain the matcher on reviewer decisions, promote it only if it wins.

The new model is scored against the live one on held-out documents. It goes live only when it automates more
documents without losing precision; otherwise it is recorded and the live matcher stays. The quality gate runs
after, because a promotion re-scores the review queue.
"""

from datetime import datetime, timedelta

from airflow.sdk import dag, task
from propdocs_client import run_stage
from propdocs_schedules import learning_schedule

DEFAULTS = {"owner": "propdocs", "retries": 1, "retry_delay": timedelta(minutes=5)}


@dag(
    dag_id="propdocs_learning",
    description="Retrain the matcher from reviewer decisions; champion/challenger promotion",
    schedule=learning_schedule(),
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULTS,
    tags=["propdocs", "machine-learning"],
    doc_md=__doc__,
)
def propdocs_learning() -> None:
    @task(task_id="train_and_evaluate")
    def train() -> dict:
        """Fit a challenger, compare it with the live matcher on held-out documents, promote if better."""
        return run_stage("TRAIN")

    @task(task_id="quality_gate", retries=0)
    def quality() -> dict:
        """Re-check the publication rule after any re-scoring."""
        return run_stage("QUALITY")

    train() >> quality()


propdocs_learning()
