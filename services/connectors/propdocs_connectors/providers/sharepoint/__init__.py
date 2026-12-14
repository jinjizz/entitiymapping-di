"""SharePoint Online document libraries, through Microsoft Graph (app-only, Sites.Selected)."""

from propdocs_connectors.providers.base import ProviderSpec
from propdocs_connectors.providers.sharepoint.provider import SharePointProvider
from propdocs_connectors.providers.sharepoint.settings import SharePointSettings
from propdocs_core.constants import SourceKind

SPEC = ProviderSpec(kind=SourceKind.SHAREPOINT, title="SharePoint Online", factory=SharePointProvider,
                    standalone=SharePointSettings)

__all__ = ["SPEC", "SharePointProvider", "SharePointSettings"]
