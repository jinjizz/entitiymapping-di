"""TEMPLATE: one line saying which repository this reads and how it authenticates."""

from propdocs_connectors.providers._template.provider import TemplateProvider
from propdocs_connectors.providers._template.settings import TemplateSettings
from propdocs_connectors.providers.base import ProviderSpec

SPEC = ProviderSpec(kind="TEMPLATE", title="Template", factory=TemplateProvider, standalone=TemplateSettings)

__all__ = ["SPEC", "TemplateProvider", "TemplateSettings"]
