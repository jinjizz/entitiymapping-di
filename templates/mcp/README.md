# MCP templates

| You want to | Start from | Lands in |
|---|---|---|
| Give Claude or an agent a new question it can ask the platform | [`platform_tool.py`](platform_tool.py) | `services/backend/propdocs_api/platform_mcp/tools/` |
| Read documents from a new repository, inside PropDocs | [`providers/_template/`](../../services/connectors/propdocs_connectors/providers/_template/) | `services/connectors/propdocs_connectors/providers/<name>/` |
| Read documents from a new repository with no PropDocs change | [`source_server/`](source_server/) | your own infrastructure |

The whole picture, with security rules and test commands, is in [`docs/MCP_GUIDE.md`](../../docs/MCP_GUIDE.md).
