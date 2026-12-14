"""Contracts for the platform MCP server, and for the template a new tool starts from.

* The server offers exactly the registry in ``platform_mcp/tools/__init__.py``.
* Every tool is read-only, typed, and documented for the model that will call it.
* The template tool follows the same rules, so copying it starts from a passing state.
"""

import importlib.util
import inspect
from collections.abc import Callable
from pathlib import Path

import anyio
import pytest

TEMPLATE = Path(__file__).resolve().parents[2] / "templates" / "mcp" / "platform_tool.py"


def _template_tool() -> Callable[..., dict]:
    spec = importlib.util.spec_from_file_location("template_platform_tool", TEMPLATE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.documents_by_type


def _tools() -> list[Callable[..., dict]]:
    from propdocs_api.platform_mcp.tools import TOOLS

    return [*TOOLS, _template_tool()]


def test_server_offers_exactly_the_registry_and_only_read_only_tools() -> None:
    from propdocs_api.platform_mcp import SERVER
    from propdocs_api.platform_mcp.tools import TOOLS

    listed = anyio.run(SERVER.list_tools)
    assert [t.name for t in listed] == [tool.__name__ for tool in TOOLS]
    assert all(t.annotations and t.annotations.read_only_hint and not t.annotations.destructive_hint
               for t in listed)


@pytest.mark.parametrize("tool", _tools(), ids=lambda tool: tool.__name__)
def test_every_tool_is_typed_and_documented(tool: Callable[..., dict]) -> None:
    signature = inspect.signature(tool)
    doc = inspect.getdoc(tool) or ""
    assert doc, f"{tool.__name__} needs a docstring: it is the description the model reads"
    assert signature.return_annotation is dict
    for name, parameter in signature.parameters.items():
        assert parameter.annotation is not inspect.Parameter.empty, f"{tool.__name__}({name}) needs a type"
        assert f"{name}:" in doc, f"{tool.__name__} must document {name} in its Args section"


def test_template_tool_runs_against_the_database() -> None:
    from propdocs_core.db import init_db

    init_db()
    result = _template_tool()("lease", limit=5)
    assert result["doc_type"] == "LEASE" and isinstance(result["documents"], list)
