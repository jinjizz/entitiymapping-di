"""Contracts that keep the connectors service plug-and-play.

* The console catalog and the provider registry list the same repository kinds.
* Every provider folder has the same layout, and the template has it too.
* Every provider implements the full contract; every standalone one can build its config from settings.
* Every MCP tool is registered read-only.
* The starter MCP server in templates/ works, unchanged, as an "Any MCP server" source.
"""

import importlib
import importlib.util
from pathlib import Path
from types import ModuleType

import anyio
import pytest
from conftest import serving

from propdocs_connectors.providers import PROVIDERS, SPECS, CheckStatus, ProviderSpec, RemoteMcpProvider
from propdocs_connectors.server import SERVER
from propdocs_core.connectors.catalog import CATALOG

PROVIDERS_DIR = Path(__file__).resolve().parents[1] / "propdocs_connectors" / "providers"
SOURCE_SERVER = Path(__file__).resolve().parents[3] / "templates" / "mcp" / "source_server" / "server.py"
CONTRACT_METHODS = ("probe", "list_files", "read_bytes")
FOLDER_FILES = {"__init__.py", "provider.py"}
STANDALONE_FILES = {"settings.py", "__main__.py", "README.md"}
PDF = b"%PDF-1.4 site plan for 98103-000123"
TOKEN = "template-test-token"


def _folders() -> list[str]:
    return sorted(p.name for p in PROVIDERS_DIR.iterdir() if p.is_dir() and not p.name.startswith("__"))


def _spec(folder: str) -> ProviderSpec:
    return importlib.import_module(f"propdocs_connectors.providers.{folder}").SPEC


def test_catalog_registry_and_folders_agree() -> None:
    assert set(CATALOG) == set(PROVIDERS)
    registered = {spec.kind for spec in SPECS}
    assert registered == {_spec(f).kind for f in _folders() if f != "_template"}


@pytest.mark.parametrize("folder", _folders())
def test_every_provider_folder_has_the_standard_layout(folder: str) -> None:
    spec = _spec(folder)
    files = {p.name for p in (PROVIDERS_DIR / folder).iterdir() if p.is_file()}
    expected = FOLDER_FILES | (STANDALONE_FILES if spec.standalone else set())
    assert expected <= files, f"providers/{folder} is missing {sorted(expected - files)}"
    provider_class = getattr(spec.factory, "__self__", spec.factory)  # classmethod factories point at their class
    for method in CONTRACT_METHODS:
        assert callable(getattr(provider_class, method, None)), f"{folder} provider is missing {method}()"


@pytest.mark.parametrize("folder", ["sharepoint", "google_drive"])
def test_cloud_providers_run_standalone_from_settings(folder: str, monkeypatch: pytest.MonkeyPatch) -> None:
    prefix = {"sharepoint": "SHAREPOINT_", "google_drive": "GDRIVE_"}[folder]
    values = {"SOURCE_NAME": "Leasing", "TENANT_ID": "t", "CLIENT_ID": "c", "CLIENT_SECRET": "s",
              "SITE_URL": "https://contoso.sharepoint.com/sites/Leasing", "FOLDER_ID": "f",
              "SERVICE_ACCOUNT_JSON": '{"type": "service_account"}'}
    for key, value in values.items():
        monkeypatch.setenv(prefix + key, value)
    config, secret = _spec(folder).standalone().provider_config()
    assert secret and config


def test_every_connectors_tool_is_read_only() -> None:
    tools = anyio.run(SERVER.list_tools)
    assert {t.name for t in tools} == {"list_sources", "list_files", "fetch_file", "test_source", "discover_server"}
    assert all(t.annotations and t.annotations.read_only_hint for t in tools)


def _load_source_server(root: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location("template_source_server", SOURCE_SERVER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ROOT = root.resolve()
    return module


def test_template_source_server_plugs_in_as_a_connector(tmp_path: Path) -> None:
    (tmp_path / "Leasing" / "98103").mkdir(parents=True)
    (tmp_path / "Leasing" / "98103" / "site plan.pdf").write_bytes(PDF)
    (tmp_path / "Leasing" / "readme.txt").write_text("not a document")
    template = _load_source_server(tmp_path)
    with serving(template.build_app(TOKEN)) as base:
        provider = RemoteMcpProvider({"url": f"{base}/mcp", "remote_source": "Leasing"}, TOKEN)
        assert [c.status for c in provider.probe()] == [CheckStatus.OK]
        assert [f.rel_path for f in provider.list_files()] == ["98103/site plan.pdf"]
        assert provider.read_bytes("98103/site plan.pdf") == PDF
        with pytest.raises(Exception):  # noqa: B017  (the wrong token never gets a session)
            RemoteMcpProvider({"url": f"{base}/mcp", "remote_source": "Leasing"}, "wrong").probe()
