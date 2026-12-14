"""Google Drive and shared-drive folders, read by a service account (drive.readonly)."""

from propdocs_connectors.providers.base import ProviderSpec
from propdocs_connectors.providers.google_drive.provider import GoogleDriveProvider
from propdocs_connectors.providers.google_drive.settings import GoogleDriveSettings
from propdocs_core.constants import SourceKind

SPEC = ProviderSpec(kind=SourceKind.GOOGLE_DRIVE, title="Google Drive", factory=GoogleDriveProvider,
                    standalone=GoogleDriveSettings)

__all__ = ["SPEC", "GoogleDriveProvider", "GoogleDriveSettings"]
