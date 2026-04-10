from __future__ import annotations

from typing import Any

from .read_file_tool import TOOL_HANDLERS as READ_FILE_TOOL_HANDLERS
from .read_file_tool import TOOLS as READ_FILE_TOOLS
from .write_file_tool import TOOL_HANDLERS as WRITE_FILE_TOOL_HANDLERS
from .write_file_tool import TOOLS as WRITE_FILE_TOOLS

TOOLS: list[dict[str, Any]] = [*READ_FILE_TOOLS, *WRITE_FILE_TOOLS]
TOOL_HANDLERS: dict[str, Any] = {
    **READ_FILE_TOOL_HANDLERS,
    **WRITE_FILE_TOOL_HANDLERS,
}


def process_tool_call(tool_name: str, tool_input: dict[str, Any]) -> str:
    handler = TOOL_HANDLERS.get(tool_name)
    if handler is None:
        return f"Error: Unknown tool '{tool_name}'"
    try:
        return handler(**tool_input)
    except TypeError as exc:
        return f"Error: Invalid arguments for {tool_name}: {exc}"
    except Exception as exc:  # pragma: no cover - defensive fallback
        return f"Error: {tool_name} failed: {exc}"

