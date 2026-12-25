# PropDocs orchestrator: Apache Airflow with the PropDocs DAGs.
# Build context is the repository root:  docker build -f services/orchestrator/Dockerfile .
FROM apache/airflow:3.4.1-python3.12

COPY --chown=airflow:root services/orchestrator/dags /opt/airflow/dags
COPY --chown=airflow:root services/orchestrator/supervise.py /opt/airflow/supervise.py
USER airflow
CMD ["python", "/opt/airflow/supervise.py"]
