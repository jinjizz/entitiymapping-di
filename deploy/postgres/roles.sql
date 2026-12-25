-- For a database administrator: what PropDocs needs when its own login may not create roles, and how to separate the
-- login that owns the tables from the one the services use every day. Run once, connected to the PropDocs database:
--
--   psql "$ADMIN_URL" -v owner=propdocs -v service=propdocs_service -v service_password="'…'" -f roles.sql
--
-- owner    the login that runs the schema job (python -m propdocs_engine.cli.migrate); it owns the tables
-- service  the login of the backend, engine, search and connectors (PDR_DATABASE_URL, with PDR_MANAGE_SCHEMA=false).
--          It reads and writes rows. It cannot change the schema, the policies, or a line of the history.
--
-- Safe to repeat. The policies themselves are created by the schema job (libs/core/propdocs_core/security.py).

\set ON_ERROR_STOP on

SELECT 'CREATE ROLE propdocs_public NOLOGIN' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'propdocs_public') \gexec
SELECT 'CREATE ROLE propdocs_app NOLOGIN' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'propdocs_app') \gexec
SELECT format('CREATE ROLE %I LOGIN', :'service') WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'service') \gexec
ALTER ROLE :"service" PASSWORD :service_password;

-- The services act as the public role for requests from the website, so row-level security applies to them.
GRANT propdocs_public TO propdocs_app;
GRANT propdocs_app TO :"service";
GRANT propdocs_public, propdocs_app TO :"owner";

-- Nobody else creates tables here (the default until Postgres 14).
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO :"owner";
