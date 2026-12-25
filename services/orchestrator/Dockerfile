# PropDocs orchestrator: Apache Airflow with the PropDocs DAGs.
# Build context is the repository root:  docker build -f services/orchestrator/Dockerfile .
FROM apache/airflow:3.4.1-python3.12

# Fixes from Debian itself since the base image was built. The other package sources in it are not needed.
USER root
RUN apt="apt-get -o Dir::Etc::sourcelist=/etc/apt/sources.list.d/debian.sources -o Dir::Etc::sourceparts=-" \
    && $apt update && $apt upgrade -y --no-install-recommends && rm -rf /var/lib/apt/lists/*
USER airflow
# The Google provider brings Ray and its Java libraries; our schedules only make HTTP requests to the backend. Nothing is
# installed later either, so pip and the old parts inside it go too.
RUN pip uninstall -y apache-airflow-providers-google ray pip

COPY --chown=airflow:root services/orchestrator/dags /opt/airflow/dags
COPY --chown=airflow:root services/orchestrator/supervise.py /opt/airflow/supervise.py
CMD ["python", "/opt/airflow/supervise.py"]
