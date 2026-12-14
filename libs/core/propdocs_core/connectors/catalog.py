"""The kinds of document repository an administrator can connect from the console.

One entry per kind: what it is, which settings it needs, and which one is the secret. The console renders
its form from this; the connectors service builds the adapter from it. Adding Box or S3 is one entry here and
one adapter in ``services/connectors``; nothing else changes.
"""

from propdocs_core.constants import SourceKind

NAME_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9 &._-]{1,60}$"


def _field(key: str, label: str, help_text: str = "", placeholder: str = "", secret: bool = False,
           optional: bool = False, multiline: bool = False, widget: str = "") -> dict:
    """One console form field. ``widget`` names a custom editor the console renders instead of a text box."""
    return {"key": key, "label": label, "help": help_text, "placeholder": placeholder, "secret": secret,
            "optional": optional, "multiline": multiline, "widget": widget}


CATALOG: dict[str, dict] = {
    SourceKind.SHAREPOINT: {
        "name": "SharePoint Online",
        "vendor": "Microsoft 365",
        "summary": "A document library on a SharePoint site, read through Microsoft Graph with app-only access.",
        "fields": [
            _field("tenant_id", "Directory (tenant) ID", "Entra admin center → Overview."),
            _field("client_id", "Application (client) ID", "App registration with Sites.Selected or Sites.Read.All."),
            _field("client_secret", "Client secret", secret=True),
            _field("site_url", "Site URL", placeholder="https://contoso.sharepoint.com/sites/Leasing"),
            _field("library", "Document library", "Usually 'Documents'.", "Documents"),
            _field("folder", "Folder", "Optional sub-folder to read, e.g. Marketing/Brochures.", optional=True),
        ],
        "permissions": "Graph application permission Sites.Selected (granted on this site only) is enough.",
    },
    SourceKind.GOOGLE_DRIVE: {
        "name": "Google Drive",
        "vendor": "Google Workspace",
        "summary": "A Drive or shared-drive folder, read by a service account the folder is shared with.",
        "fields": [
            _field("service_account_json", "Service account key (JSON)", "IAM → Service accounts → Keys → JSON.",
                   secret=True, multiline=True),
            _field("folder_id", "Folder ID", "The last part of the folder's URL.", "1AbCdEfGhIjKlMnOp"),
        ],
        "permissions": "Share the folder with the service account's email as Viewer. Scope: drive.readonly.",
    },
    SourceKind.MCP_REMOTE: {
        "name": "Any MCP server",
        "vendor": "Model Context Protocol",
        "summary": "Any MCP server: an official Box, Dropbox or DMS server, or your own. Discover its tools, map them.",
        "fields": [
            _field("url", "Server URL", "Streamable HTTP endpoint.", "https://dms.internal.example/mcp"),
            _field("remote_source", "Source name on that server", "Fills {source} in the tool arguments.",
                   "Leasing", optional=True),
            _field("token", "Bearer token", "Optional; sent as Authorization: Bearer.", secret=True, optional=True),
            _field("mapping", "Tool mapping", "Only for servers that do not speak the PropDocs contract.",
                   optional=True, widget="mcp_mapping"),
        ],
        "permissions": "Any MCP server: Discover lists its tools; map the one that lists files and the one that "
                       "reads a file. Servers speaking list_files / fetch_file need no mapping.",
    },
    SourceKind.LOCAL_FOLDER: {
        "name": "Network share",
        "vendor": "SMB / NFS / exported folder",
        "summary": "A folder mounted into the connectors service, e.g. a file server or a SharePoint export.",
        "fields": [
            _field("path", "Folder", "Relative to the connectors service's mount root.", "Leasing archive"),
        ],
        "permissions": "Read-only mount. Paths outside the mount root are refused.",
    },
}


def secret_field(kind: str) -> str | None:
    return next((f["key"] for f in CATALOG[kind]["fields"] if f["secret"]), None)


def config_problems(kind: str, config: dict, has_secret: bool) -> list[str]:
    entry = CATALOG.get(kind)
    if entry is None:
        return [f"unknown connector kind {kind}"]
    problems = [f"{f['label']} is required" for f in entry["fields"]
                if not f["optional"] and not f["secret"] and not str(config.get(f["key"], "")).strip()]
    secret = next((f for f in entry["fields"] if f["secret"]), None)
    if secret and not secret["optional"] and not has_secret:
        problems.append(f"{secret['label']} is required")
    return problems
