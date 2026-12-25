# PropDocs entity-resolution engine (job worker).
# Build context is the repository root (the shared core library lives in libs/core):
#   docker build -f services/engine/Dockerfile .
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
# Reads scanned pages. More languages: --build-arg OCR_PACKAGES="tesseract-ocr tesseract-ocr-hin tesseract-ocr-mar",
# then PDR_OCR_LANGUAGES=eng+hin+mar.
ARG OCR_PACKAGES="tesseract-ocr"
RUN apt-get update && apt-get install -y --no-install-recommends ${OCR_PACKAGES} && rm -rf /var/lib/apt/lists/*
RUN useradd --uid 10001 --create-home propdocs
WORKDIR /srv

# Core first: it changes less often than the service, so its layer caches across service edits.
# constraints.txt fixes every version, the packages our packages bring along included.
COPY constraints.txt /src/
COPY libs/core /src/libs/core
RUN pip install -c /src/constraints.txt /src/libs/core
COPY services/engine /src/services/engine
# setuptools and wheel only build packages; what is not in the image cannot have a weakness.
RUN pip install -c /src/constraints.txt /src/services/engine && rm -rf /src && pip uninstall -y setuptools wheel

RUN mkdir -p /data && chown propdocs:propdocs /data
USER 10001
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 CMD python -m propdocs_engine.healthcheck || exit 1
CMD ["python", "-m", "propdocs_engine"]
