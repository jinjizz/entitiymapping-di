# PropDocs backend API (listings + admin console API).
# Build context is the repository root (the shared core library lives in libs/core):
#   docker build -f services/backend/Dockerfile .
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN useradd --uid 10001 --create-home propdocs
WORKDIR /srv

# Core first: it changes less often than the service, so its layer caches across service edits.
COPY libs/core /src/libs/core
RUN pip install /src/libs/core
COPY services/backend /src/services/backend
RUN pip install /src/services/backend

RUN mkdir -p /data && chown propdocs:propdocs /data
USER propdocs
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 CMD python -c "import urllib.request,sys; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)" || exit 1
CMD ["uvicorn", "propdocs_api.main:APP", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--proxy-headers"]
