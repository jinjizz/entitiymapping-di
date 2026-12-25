"""Backend API service: listings (public, read-only), the admin console API, sign-in, and the platform MCP.

The API reads and writes the database, enqueues jobs for the engine and calls the search and connectors
services. It never runs pipeline code itself. Run: uvicorn propdocs_api.main:APP --port 8000"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from propdocs_api import platform_mcp
from propdocs_api.identity.client import SameSiteOnly, limit_public
from propdocs_api.identity.roles import area_guard
from propdocs_api.identity.session import console_actor
from propdocs_api.routes import (
    admin_connections,
    admin_documents,
    admin_environment,
    admin_matching,
    admin_ops,
    admin_people,
    admin_platform,
    admin_properties,
    admin_runs,
    auth,
    auth_directory,
    enquiries,
    health,
    internal,
    listings,
    scim,
    site_content,
)
from propdocs_core import environment, runtime
from propdocs_core.config import SETTINGS
from propdocs_core.crypto import using_dev_secret
from propdocs_core.db import get_session, init_db, session_scope
from propdocs_core.logs import configure_logging
from propdocs_core.observability import RequestTrace
from propdocs_core.preflight import require_safe_configuration

configure_logging("backend")
LOG = logging.getLogger("backend")


def refresh_runtime(session: Session = Depends(get_session)) -> None:
    """Apply settings changed in the console (rate-limited inside ``runtime.apply``)."""
    runtime.apply(session)


def create_app() -> FastAPI:
    require_safe_configuration()
    init_db()
    with session_scope() as session:
        runtime.apply(session, force=True)
        if environment.ensure_airflow_password(session):
            LOG.info("made up a password for Airflow; set your own in the console to sign in to it yourself")
    if using_dev_secret():
        LOG.warning("PDR_SECRET_KEY is the development default; set a random value before storing real secrets")
    mcp_app, gated_mcp = platform_mcp.build_app()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        async with platform_mcp.lifespan(mcp_app):
            yield

    production = SETTINGS.ENVIRONMENT == "production"
    app = FastAPI(title="PropDocs Resolver", version="2.0.0", lifespan=lifespan,
                  description="Connect, resolve and publish property documents with human-in-the-loop review.",
                  openapi_url=None if production else "/openapi.json")  # also switches /docs off
    if not production:  # the browser apps reach the API through their own address; only development crosses origins
        app.add_middleware(CORSMiddleware, allow_origins=SETTINGS.CORS_ORIGINS, allow_methods=["*"],
                           allow_headers=["*"], allow_credentials=True)
    app.add_middleware(SameSiteOnly)
    app.add_middleware(RequestTrace, service="backend")  # outermost: sees every answer, refusals too
    app.include_router(health.ROUTER)
    # Settings saved in the console reach every route, not only the console's own.
    fresh = Depends(refresh_runtime)
    for router in (listings.ROUTER, site_content.PUBLIC, enquiries.PUBLIC):
        app.include_router(router, dependencies=[Depends(limit_public), fresh])
    for router in (auth.ROUTER, auth_directory.ROUTER, internal.ROUTER):
        app.include_router(router, dependencies=[fresh])
    # Sign-in enforcement for every console route when it is switched on, and fresh console-edited settings.
    # Each console area is also gated by role (identity/roles.py): reads and changes separately.
    gate = [Depends(console_actor), fresh]
    areas = ((admin_documents.ROUTER, "documents"), (admin_matching.ROUTER, "matching"),
             (admin_ops.ROUTER, "operations"), (site_content.ADMIN, "website"), (enquiries.ADMIN, "enquiries"),
             (admin_platform.ROUTER, "platform"), (admin_people.ROUTER, "platform"),
             (admin_connections.ROUTER, "connections"),
             (admin_properties.ROUTER, "properties"), (admin_runs.ROUTER, "operations"),
             (admin_environment.ROUTER, "platform"))
    for router, area in areas:
        app.include_router(router, dependencies=[*gate, Depends(area_guard(area))])
    scim.install(app)
    app.mount(platform_mcp.MCP_PATH, gated_mcp)
    return app


APP = create_app()
