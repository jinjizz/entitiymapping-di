"""SharePoint Online document library, read through Microsoft Graph with app-only access.

Auth      client credentials against Entra ID; Graph permission ``Sites.Selected`` granted on this site only.
Throttle  429 / 503 are retried with Retry-After (see ``_http.get_with_backoff``).
Listing   walks the library (or one folder of it) for PDFs, following ``@odata.nextLink`` pages.
sha256    Graph does not publish one, so each file is hashed once per version (its eTag) and remembered.
"""

from collections.abc import Iterator
from hashlib import sha256
from urllib.parse import quote, urlparse

import httpx

from propdocs_connectors.errors import SourceError
from propdocs_connectors.providers._http import TIMEOUT, TokenCache, get_with_backoff, is_pdf, source_file
from propdocs_connectors.providers.base import Check
from propdocs_core.connectors.base import SourceFile

GRAPH = "https://graph.microsoft.com/v1.0"
GRAPH_SCOPE = "https://graph.microsoft.com/.default"
_SHA256_BY_ETAG: dict[str, str] = {}


class SharePointProvider:
    kind = "SHAREPOINT"

    def __init__(self, config: dict, secret: str, http: httpx.Client | None = None) -> None:
        self.config, self._secret = config, secret
        self._http = http or httpx.Client(timeout=TIMEOUT, follow_redirects=True)
        self._token = TokenCache(self._fetch_token)
        self._drive_id = ""

    # -- contract ---------------------------------------------------------------------------------------------

    def probe(self) -> list[Check]:
        site, drive = self._site_and_drive()
        return [Check.ok("auth", "Entra issued an app-only token for Microsoft Graph."),
                Check.ok("site", f"Site found: {site.get('displayName', site.get('name'))}."),
                Check.ok("library", f"Library found: {drive['name']}.")]

    def list_files(self) -> Iterator[SourceFile]:
        self._ensure_drive()
        for rel_path, item in self._walk((self.config.get("folder") or "").strip("/")):
            etag = item.get("eTag", rel_path)
            if etag not in _SHA256_BY_ETAG:
                _SHA256_BY_ETAG[etag] = sha256(self.read_bytes(rel_path)).hexdigest()
            yield source_file(rel_path, int(item.get("size", 0)), _SHA256_BY_ETAG[etag], item["lastModifiedDateTime"])

    def read_bytes(self, rel_path: str) -> bytes:
        self._ensure_drive()
        return self._get(f"{GRAPH}/drives/{self._drive_id}/root:/{quote(rel_path)}:/content").content

    # -- Graph ------------------------------------------------------------------------------------------------

    def _fetch_token(self) -> dict:
        response = self._http.post(
            f"https://login.microsoftonline.com/{self.config['tenant_id']}/oauth2/v2.0/token",
            data={"grant_type": "client_credentials", "client_id": self.config["client_id"],
                  "client_secret": self._secret, "scope": GRAPH_SCOPE})
        body = response.json()
        if response.status_code != 200:
            raise SourceError(f"Entra refused the app credentials: {body.get('error_description', body)}"[:300])
        return body

    def _get(self, url: str) -> httpx.Response:
        response = get_with_backoff(self._http, url, headers=self._token.header())
        if response.status_code == 403:
            raise SourceError("Graph denied access: grant Sites.Selected on this site (or Sites.Read.All)")
        if response.status_code == 404:
            raise SourceError(f"not found: {urlparse(url).path}")
        response.raise_for_status()
        return response

    def _site_and_drive(self) -> tuple[dict, dict]:
        parsed = urlparse(self.config["site_url"])
        site = self._get(f"{GRAPH}/sites/{parsed.hostname}:{parsed.path.rstrip('/') or '/'}").json()
        drives = self._get(f"{GRAPH}/sites/{site['id']}/drives").json().get("value", [])
        library = self.config.get("library") or "Documents"
        drive = next((d for d in drives if d.get("name") == library), None)
        if drive is None:
            found = ", ".join(d.get("name", "?") for d in drives) or "none"
            raise SourceError(f"library {library!r} not found on the site (found: {found})")
        self._drive_id = drive["id"]
        return site, drive

    def _ensure_drive(self) -> None:
        if not self._drive_id:
            self._site_and_drive()

    def _walk(self, path: str) -> Iterator[tuple[str, dict]]:
        for item in self._children(path):
            rel_path = f"{path}/{item['name']}" if path else item["name"]
            if "folder" in item:
                yield from self._walk(rel_path)
            elif is_pdf(item["name"], item.get("file", {}).get("mimeType", "")):
                yield rel_path, item

    def _children(self, path: str) -> Iterator[dict]:
        root = f"{GRAPH}/drives/{self._drive_id}/root"
        url = f"{root}:/{quote(path)}:/children" if path else f"{root}/children"
        while url:
            page = self._get(url).json()
            yield from page.get("value", [])
            url = page.get("@odata.nextLink", "")
