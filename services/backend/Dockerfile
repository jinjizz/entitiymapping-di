# PropDocs backend API (listings + admin console API).
# Build context is the repository root (the shared core library lives in libs/core):
#   docker build -f services/backend/Dockerfile .
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN useradd --uid 10001 --create-home propdocs
WORKDIR /srv

# Core first: it changes less often than the service, so its layer caches across service edits.
# constraints.txt fixes every version, the packages our packages bring along included.
COPY constraints.txt /src/
COPY libs/core /src/libs/core
RUN pip install -c /src/constraints.txt /src/libs/core
COPY services/backend /src/services/backend
# setuptools and wheel only build packages; what is not in the image cannot have a weakness.
RUN pip install -c /src/constraints.txt /src/services/backend && rm -rf /src && pip uninstall -y setuptools wheel

RUN mkdir -p /data && chown propdocs:propdocs /data
USER 10001
# Processes in this container. On Kubernetes set 1 and let the autoscaler add pods. Several processes add up their
# metrics through files in that folder.
ENV WEB_CONCURRENCY=2 PROMETHEUS_MULTIPROC_DIR=/tmp/metrics
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 CMD python -c "import urllib.request,sys; urllib.request.urlopen('http://127.0.0.1:8000/api/health/ready', timeout=3)" || exit 1
CMD ["uvicorn", "propdocs_api.main:APP", "--host", "0.0.0.0", "--port", "8000", "--no-server-header", "--no-access-log", "--timeout-graceful-shutdown", "25"]
