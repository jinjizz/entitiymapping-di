"""A Google Drive or shared-drive folder, read by a service account the folder is shared with.

Auth      a signed JWT assertion (RS256) exchanged for a ``drive.readonly`` token; no domain-wide delegation.
Throttle  429 / 503 are retried with Retry-After (see ``_http.get_with_backoff``).
Listing   walks the folder tree for PDFs, following ``nextPageToken`` pages.
sha256    Drive publishes ``sha256Checksum``; a file without one is hashed once on read.
"""

import json
import time
from collections.abc import Iterator
from hashlib import sha256

import httpx
import jwt

from propdocs_connectors.errors import SourceError
from propdocs_connectors.providers._http import TIMEOUT, TokenCache, get_with_backoff, is_pdf, source_file
from propdocs_connectors.providers.base import Check
from propdocs_core.connectors.base import SourceFile

DRIVE = "https://www.googleapis.com/drive/v3"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.readonly"
FOLDER_MIME = "application/vnd.google-apps.folder"
LIST_FIELDS = "nextPageToken,files(id,name,mimeType,size,sha256Checksum,modifiedTime)"


class GoogleDriveProvider:
    kind = "GOOGLE_DRIVE"

    def __init__(self, config: dict, secret: str, http: httpx.Client | None = None) -> None:
        self.config = config
        self.key = _service_account_key(secret)
        self._http = http or httpx.Client(timeout=TIMEOUT, follow_redirects=True)
        self._token = TokenCache(self._fetch_token)
        self._file_ids: dict[str, str] = {}

    # -- contract ---------------------------------------------------------------------------------------------

    def probe(self) -> list[Check]:
        folder = self._get(f"{DRIVE}/files/{self.config['folder_id']}",
                           {"fields": "id,name,mimeType", "supportsAllDrives": "true"}).json()
        return [Check.ok("auth", f"Service account {self.key['client_email']} authenticated."),
                Check.ok("folder", f"Folder found: {folder['name']}.")]

    def list_files(self) -> Iterator[SourceFile]:
        for rel_path, item in self._walk(self.config["folder_id"], ""):
            self._file_ids[rel_path] = item["id"]
            digest = item.get("sha256Checksum") or sha256(self.read_bytes(rel_path)).hexdigest()
            yield source_file(rel_path, int(item.get("size", 0)), digest, item["modifiedTime"])

    def read_bytes(self, rel_path: str) -> bytes:
        if rel_path not in self._file_ids:
            for _ in self.list_files():  # fills the path -> file id map
                pass
        file_id = self._file_ids.get(rel_path)
        if file_id is None:
            raise SourceError(f"{rel_path} is no longer in the folder")
        return self._get(f"{DRIVE}/files/{file_id}", {"alt": "media", "supportsAllDrives": "true"}).content

    # -- Drive API --------------------------------------------------------------------------------------------

    def _fetch_token(self) -> dict:
        now = int(time.time())
        claims = {"iss": self.key["client_email"], "scope": DRIVE_SCOPE, "aud": GOOGLE_TOKEN,
                  "iat": now, "exp": now + 3600}
        assertion = jwt.encode(claims, self.key["private_key"], algorithm="RS256")
        response = self._http.post(GOOGLE_TOKEN, data={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion})
        body = response.json()
        if response.status_code != 200:
            raise SourceError(f"Google refused the service account: {body.get('error_description', body)}"[:300])
        return body

    def _get(self, url: str, params: dict | None = None) -> httpx.Response:
        response = get_with_backoff(self._http, url, params=params, headers=self._token.header())
        if response.status_code == 404:
            raise SourceError(f"folder not found or not shared with {self.key.get('client_email')}")
        response.raise_for_status()
        return response

    def _walk(self, folder_id: str, prefix: str) -> Iterator[tuple[str, dict]]:
        page_token = ""
        while True:
            params = {"q": f"'{folder_id}' in parents and trashed = false", "pageSize": 1000, "fields": LIST_FIELDS,
                      "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"}
            if page_token:
                params["pageToken"] = page_token
            page = self._get(f"{DRIVE}/files", params).json()
            for item in page.get("files", []):
                rel_path = f"{prefix}/{item['name']}" if prefix else item["name"]
                if item["mimeType"] == FOLDER_MIME:
                    yield from self._walk(item["id"], rel_path)
                elif is_pdf(item["name"], item["mimeType"]):
                    yield rel_path, item
            page_token = page.get("nextPageToken", "")
            if not page_token:
                return


def _service_account_key(secret: str) -> dict:
    try:
        key = json.loads(secret)
    except ValueError as exc:
        raise SourceError("service account key is not valid JSON") from exc
    if key.get("type") != "service_account":
        raise SourceError("key is not a service account key (type must be service_account)")
    return key
