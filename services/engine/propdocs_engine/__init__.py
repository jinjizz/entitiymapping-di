"""PropDocs entity-resolution engine.

A worker service that turns raw files into governed property mappings:

- ``pipeline.ingest``   CONNECT: sync sources, detect new/changed/removed files, run the PDF engine
- ``pdf``               extraction (pypdfium2, pypdf fallback), doc-type classification, lease signals
- ``matching``          blocking by code/parcel/alias/ZIP, fuzzy address similarity, scoring, routing
- ``pipeline.resolve``  RESOLVE: score, route, flag conflicts, resolve lease succession, second pass
- ``worker``            claims jobs from the shared queue, heartbeats, scheduled sync
- ``seed`` / ``cli``    deterministic demo corpus and operational commands
"""
