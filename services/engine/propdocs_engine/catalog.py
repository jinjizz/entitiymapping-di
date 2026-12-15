"""Publish PropDocs metadata to a data catalogue (DataHub): datasets, schemas, owners, glossary and lineage.

What is published is the *map* of the platform, at dataset level:

    document repositories ──► object store ──┐
            │                                ▼
            └────────────────────────► DOCUMENTS ──► MATCH_CANDIDATES ──► ASSIGNMENTS ──► listing index ──► website
                         PROPERTIES, ALIASES, MATCH_MODELS ──┘                 ▲
                                                               AUDIT_LOG (human decisions)

Every Postgres table comes with its schema (generated from the ORM, so it cannot drift), a description, an
owner, glossary terms and a row count. Individual PDFs are deliberately **not** catalogue entities: at enterprise
scale that is millions of entities with no one browsing them. Per-document lineage lives in AUDIT_LOG and the
object store; the catalogue links to it.

Output is DataHub's own wire format, Metadata Change Proposals, sent to the metadata service's REST endpoint
(``PDR_DATAHUB_GMS_URL``) or written as a JSON file that ``datahub ingest`` loads (``PDR_CATALOG_FILE``). Using the
wire format directly keeps the SDK and its pinned dependencies out of the engine.
"""

import json
import logging
import time
from pathlib import Path

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import propdocs_core.models as models
from propdocs_core.config import SETTINGS
from propdocs_core.db import Base

LOG = logging.getLogger(__name__)
ENV = "PROD"
OWNER = "urn:li:corpGroup:propdocs-platform"
ACTOR = "urn:li:corpuser:propdocs"
GLOSSARY = {
    "Property": "A real-world entity in the master list: one parcel with its code, address and postcode.",
    "Document": "A file found in a document repository, identified by its content hash (sha256).",
    "Match": "A link from a document to the property it is about, with the evidence that supports it.",
    "MatchConfidence": "How likely a match is to be right: calibrated on reviewed documents, checked on unseen ones.",
    "HumanApproval": "A person confirmed or corrected a match; every approval is in the audit log.",
}
TABLE_TERMS = {
    "PROPERTIES": ["Property"], "DOCUMENTS": ["Document"], "MATCH_CANDIDATES": ["Match", "MatchConfidence"],
    "ASSIGNMENTS": ["Match", "HumanApproval"], "AUDIT_LOG": ["HumanApproval"], "ALIASES": ["HumanApproval"],
    "MATCH_MODELS": ["MatchConfidence"],
}
TABLE_UPSTREAMS = {
    "MATCH_CANDIDATES": ["DOCUMENTS", "PROPERTIES", "ALIASES", "MATCH_MODELS"],
    "ASSIGNMENTS": ["MATCH_CANDIDATES", "AUDIT_LOG"],
    "ALIASES": ["AUDIT_LOG"],
}
CATALOGUED_TABLES = ("PROPERTIES", "SOURCES", "DOCUMENTS", "MATCH_CANDIDATES", "ASSIGNMENTS", "AUDIT_LOG", "ALIASES",
                     "MATCH_MODELS", "JOBS")
_TYPES = {"INTEGER": "NumberType", "FLOAT": "NumberType", "BOOLEAN": "BooleanType", "DATETIME": "TimeType",
          "JSON": "MapType"}


def table_urn(table: str) -> str:
    return f"urn:li:dataset:(urn:li:dataPlatform:postgres,propdocs.public.{table},{ENV})"


def source_urn(kind: str, name: str) -> str:
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in name)  # URN parts may not hold , ( ) or spaces
    return f"urn:li:dataset:(urn:li:dataPlatform:{kind.lower()},{safe},{ENV})"


OBJECT_STORE_URN = f"urn:li:dataset:(urn:li:dataPlatform:s3,{SETTINGS.S3_BUCKET}/documents,{ENV})"
INDEX_URN = f"urn:li:dataset:(urn:li:dataPlatform:elasticsearch,propdocs-listings,{ENV})"
SITE_URN = f"urn:li:dataset:(urn:li:dataPlatform:propdocs,public-listings,{ENV})"


def _mcp(urn: str, aspect_name: str, aspect: dict, entity_type: str = "dataset") -> dict:
    return {"entityType": entity_type, "entityUrn": urn, "changeType": "UPSERT", "aspectName": aspect_name,
            "aspect": {"json": aspect}}


def _stamp() -> dict:
    return {"time": int(time.time() * 1000), "actor": ACTOR}


def _dataset(urn: str, name: str, description: str, custom: dict | None = None, terms: list[str] | None = None,
             upstreams: list[str] | None = None) -> list[dict]:
    out = [
        _mcp(urn, "datasetProperties", {"name": name, "description": description,
                                        "customProperties": {k: str(v) for k, v in (custom or {}).items()}}),
        _mcp(urn, "ownership", {"owners": [{"owner": OWNER, "type": "TECHNICAL_OWNER"}], "lastModified": _stamp()}),
    ]
    if terms:
        out.append(_mcp(urn, "glossaryTerms", {"terms": [{"urn": f"urn:li:glossaryTerm:PropDocs.{t}"} for t in terms],
                                               "auditStamp": _stamp()}))
    if upstreams:
        out.append(_mcp(urn, "upstreamLineage", {"upstreams": [
            {"dataset": up, "type": "TRANSFORMED", "auditStamp": _stamp()} for up in upstreams]}))
    return out


def _schema(table) -> dict:  # noqa: ANN001  (SQLAlchemy Table)
    fields = []
    for column in table.columns:
        native = column.type.__class__.__name__.upper()
        kind = _TYPES.get(native, "StringType")
        fields.append({"fieldPath": column.name, "nativeDataType": native, "nullable": bool(column.nullable),
                       "type": {"type": {f"com.linkedin.schema.{kind}": {}}},
                       "isPartOfKey": bool(column.primary_key)})
    return {"schemaName": table.name, "platform": "urn:li:dataPlatform:postgres", "version": 0, "hash": "",
            "platformSchema": {"com.linkedin.schema.OtherSchema": {"rawSchema": ""}}, "fields": fields}


def _table_docs() -> dict[str, str]:
    docs = {}
    for mapper in Base.registry.mappers:
        cls = mapper.class_
        docs[cls.__tablename__] = " ".join((cls.__doc__ or "").split())
    return docs


def build_proposals(session: Session) -> list[dict]:
    """Every metadata change proposal for the current state of the platform."""
    proposals: list[dict] = []
    for term, definition in GLOSSARY.items():
        proposals.append(_mcp(f"urn:li:glossaryTerm:PropDocs.{term}", "glossaryTermInfo",
                              {"name": term, "definition": definition, "termSource": "INTERNAL"},
                              entity_type="glossaryTerm"))
    sources = session.scalars(select(models.Source)).all()
    source_urns = []
    for source in sources:
        urn = source_urn(source.kind, source.name)
        source_urns.append(urn)
        files = session.scalar(select(func.count()).where(models.Document.source_id == source.id)) or 0
        description = f"Document repository read through the connectors service ({source.kind})."
        custom = {"files": files, "last_synced_at": source.last_synced_at}
        proposals += _dataset(urn, source.name, description, custom, ["Document"])
    proposals += _dataset(OBJECT_STORE_URN, "Document bytes",
                          "Original files, stored once per sha256 at documents/<2>/<2>/<sha256>.pdf. Written by the "
                          "engine on every sync; the API streams PDFs from here.",
                          {"store": SETTINGS.OBJECT_STORE, "key_scheme": "sha256"}, ["Document"], source_urns)
    docs = _table_docs()
    tables = {t.name: t for t in Base.metadata.sorted_tables}
    for name in CATALOGUED_TABLES:
        table = tables[name]
        rows = session.scalar(select(func.count()).select_from(table)) or 0
        upstreams = [table_urn(u) for u in TABLE_UPSTREAMS.get(name, [])]
        if name == "DOCUMENTS":
            upstreams = [*source_urns, OBJECT_STORE_URN]
        proposals += _dataset(table_urn(name), name, docs.get(name, ""), {"rows": rows}, TABLE_TERMS.get(name),
                              upstreams)
        proposals.append(_mcp(table_urn(name), "schemaMetadata", _schema(table)))
        proposals.append(_mcp(table_urn(name), "datasetProfile", {"timestampMillis": int(time.time() * 1000),
                                                                  "rowCount": rows, "columnCount": len(table.columns)}))
    proposals += _dataset(INDEX_URN, "Listing search index",
                          "Typo-tolerant search over properties with published documents. A projection of "
                          "Postgres, rebuilt at any time.", {}, ["Property"],
                          [table_urn("ASSIGNMENTS"), table_urn("PROPERTIES")])
    proposals += _dataset(SITE_URN, "Public listings", "What the public website shows: only documents with a "
                          "calibrated match or a human approval, of a public document type.", {},
                          ["Match", "HumanApproval"], [INDEX_URN, table_urn("ASSIGNMENTS")])
    return proposals


def emit(proposals: list[dict]) -> dict:
    """Send to DataHub's REST endpoint and/or write the JSON file. Returns what was done."""
    done: dict = {"proposals": len(proposals)}
    if SETTINGS.CATALOG_FILE:
        path = Path(SETTINGS.CATALOG_FILE)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(proposals, indent=1, default=str), encoding="utf-8")
        done["file"] = str(path)
    if SETTINGS.DATAHUB_GMS_URL:
        headers = {"X-RestLi-Protocol-Version": "2.0.0"}
        if SETTINGS.DATAHUB_TOKEN:
            headers["Authorization"] = f"Bearer {SETTINGS.DATAHUB_TOKEN}"
        with httpx.Client(base_url=SETTINGS.DATAHUB_GMS_URL, headers=headers, timeout=30) as client:
            for mcp in proposals:
                proposal = {**{k: v for k, v in mcp.items() if k != "aspect"},
                            "aspect": {"value": json.dumps(mcp["aspect"]["json"], default=str),
                                       "contentType": "application/json"}}
                client.post("/aspects?action=ingestProposal", json={"proposal": proposal}).raise_for_status()
        done["datahub"] = SETTINGS.DATAHUB_GMS_URL
    if len(done) == 1:
        done["skipped"] = "no catalogue configured: set PDR_DATAHUB_GMS_URL or PDR_CATALOG_FILE"
    LOG.info("catalogue: %s", done)
    return done


def publish_catalog(session: Session) -> dict:
    """Build and emit the platform's metadata. Safe to run on every pipeline run: every aspect is an upsert."""
    return emit(build_proposals(session))
