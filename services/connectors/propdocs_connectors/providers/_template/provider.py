"""TEMPLATE provider. Copy the whole ``_template/`` folder to ``providers/<name>/`` and fill in the three
``_vendor_*`` calls. Everything else is done: the PDF filter, path scoping, sha256, the connection test, the call
log, the console form, and running as its own MCP server.
"""

from collections.abc import Iterator
from hashlib import sha256

import httpx

from propdocs_connectors.errors import SourceError
from propdocs_connectors.providers._http import TIMEOUT, is_pdf, source_file
from propdocs_connectors.providers.base import Check
from propdocs_core.connectors.base import SourceFile


class TemplateProvider:
    kind = "TEMPLATE"  # the SourceKind value

    def __init__(self, config: dict, secret: str, http: httpx.Client | None = None) -> None:
        self.config = config  # the catalog fields, as typed in the console (or built by settings.py)
        self._secret = secret  # decrypted only inside the connectors service
        self._http = http or httpx.Client(timeout=TIMEOUT, follow_redirects=True)

    # -- contract ---------------------------------------------------------------------------------------------

    def probe(self) -> list[Check]:
        """Authenticate and find the configured location. Raise SourceError with a message an admin can act on."""
        location = self._vendor_location()
        return [Check.ok("auth", "Credentials accepted."), Check.ok("location", f"Found: {location['name']}.")]

    def list_files(self) -> Iterator[SourceFile]:
        for item in self._vendor_list():
            if not is_pdf(item["path"], item.get("mime", "")):
                continue
            digest = item.get("sha256") or sha256(self.read_bytes(item["path"])).hexdigest()
            yield source_file(item["path"], int(item["size"]), digest, item["modified"])

    def read_bytes(self, rel_path: str) -> bytes:
        if rel_path.startswith("/") or ".." in rel_path.split("/"):
            raise SourceError("path is outside the configured location")
        return self._vendor_download(rel_path)

    # -- the three vendor calls ---------------------------------------------------------------------------------

    def _vendor_location(self) -> dict:
        """GET the folder / bucket / cabinet named in config; return at least {"name": ...}."""
        raise NotImplementedError

    def _vendor_list(self) -> Iterator[dict]:
        """Yield {"path", "size", "modified" (ISO 8601), optional "mime", optional "sha256"}, following pages."""
        raise NotImplementedError

    def _vendor_download(self, rel_path: str) -> bytes:
        """Return the bytes of one file."""
        raise NotImplementedError
