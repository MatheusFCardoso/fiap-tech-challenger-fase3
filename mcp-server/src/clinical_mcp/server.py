import asyncio
import json
import logging

import mcp.types as types
import psycopg
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server
from pydantic import ValidationError
from pydantic_core import to_jsonable_python

from clinical_mcp.config import load_settings
from clinical_mcp.database.connection import snapshot
from clinical_mcp.services.errors import ClinicalError
from clinical_mcp.services.queries import query
from clinical_mcp.tools import (
    allergies, clinical_notes, conditions, encounters, exam_orders, medications,
    observations, patients, procedures,
)

server = Server("clinical-mcp")
modules = (patients, conditions, medications, allergies, encounters, procedures,
           observations, clinical_notes, exam_orders)
tools = {tool.name: tool for module in modules for tool in module.TOOLS}
settings = load_settings()
logger = logging.getLogger("clinical_mcp")


@server.list_tools()
async def list_tools():
    return [
        types.Tool(
            name=t.name, description=t.description, inputSchema=t.arguments.model_json_schema(),
            annotations=types.ToolAnnotations(readOnlyHint=True, openWorldHint=False),
        )
        for t in tools.values()
    ]


@server.call_tool(validate_input=False)
async def call_tool(name, arguments):
    code = None
    try:
        tool = tools.get(name)
        if tool is None:
            raise ClinicalError("INVALID_ARGUMENT")
        args = tool.arguments.model_validate(arguments)
        async with asyncio.timeout(12), snapshot() as db:
            payload = to_jsonable_python(await query(db, tool, args, settings))
    except ValidationError:
        code = "INVALID_ARGUMENT"
    except ClinicalError as exc:
        code = str(exc)
    except (TimeoutError, psycopg.errors.QueryCanceled):
        code = "QUERY_TIMEOUT"
    except psycopg.errors.InsufficientPrivilege:
        code = "ACCESS_DENIED"
    except psycopg.OperationalError:
        code = "DATABASE_UNAVAILABLE"
    except Exception:
        code = "INTERNAL_ERROR"
    if code:
        payload = {"error": {"code": code}}
    logger.info(json.dumps({"tool": name if name in tools else None, "result": code or "ok"}))
    return types.CallToolResult(
        isError=bool(code), structuredContent=payload,
        content=[types.TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))],
    )


async def main():
    async with stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())


if __name__ == "__main__":
    logging.basicConfig(format="%(message)s", level=logging.WARNING)
    logger.setLevel(logging.INFO)
    asyncio.run(main())
