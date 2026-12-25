# PropDocs connectors service: document repositories exposed as MCP tools (streamable HTTP on :8200/mcp).
# Build context is the repository root:  docker build -f services/connectors/Dockerfile .
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN useradd --uid 10001 --create-home propdocs
WORKDIR /srv

# constraints.txt fixes every version, the packages our packages bring along included.
COPY constraints.txt /src/
COPY libs/core /src/libs/core
RUN pip install -c /src/constraints.txt /src/libs/core
COPY services/connectors /src/services/connectors
# setuptools and wheel only build packages; what is not in the image cannot have a weakness.
RUN pip install -c /src/constraints.txt /src/services/connectors && rm -rf /src && pip uninstall -y setuptools wheel

USER 10001
ENV PDR_MCP_HOST=0.0.0.0
EXPOSE 8200
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=5 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8200/health', timeout=3)" || exit 1
CMD ["python", "-m", "propdocs_connectors"]
