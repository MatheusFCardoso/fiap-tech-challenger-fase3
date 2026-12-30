import asyncio
import os

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from .contracts import LabError


def leaves(exc):
    if isinstance(exc, BaseExceptionGroup):
        for child in exc.exceptions:
            yield from leaves(child)
    else:
        yield exc


async def exchange(name, arguments):
    url = os.getenv("MCP_URL", "http://mcp-http:8000/mcp/")
    async with asyncio.timeout(20), streamable_http_client(url) as (reader, writer, _):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            if name is None:
                page = await session.list_tools()
                tools = list(page.tools)
                while page.nextCursor:
                    page = await session.list_tools(cursor=page.nextCursor)
                    tools.extend(page.tools)
                return [t.model_dump(mode="json", exclude_none=True) for t in tools]
            result = await session.call_tool(name, arguments)
            data = result.structuredContent
            if result.isError:
                code = (data or {}).get("error", {}).get("code", "TOOL_ERROR")
                raise LabError(f"Erro MCP: {code}")
            if not isinstance(data, dict):
                raise LabError("Resposta MCP sem dados estruturados.")
            return data


def execute(name=None, arguments=None):
    try:
        return asyncio.run(exchange(name, arguments or {}))
    except Exception as exc:
        for cause in leaves(exc):
            if isinstance(cause, LabError):
                raise cause from None
            if isinstance(cause, (TimeoutError, httpx.TimeoutException)):
                raise LabError("Tempo de espera MCP esgotado.") from None
            if isinstance(cause, httpx.HTTPStatusError):
                status = cause.response.status_code
                label = "Falha de autenticação" if status in (401, 403) else "Falha de conexão"
                raise LabError(f"{label} MCP (HTTP {status}).") from None
        raise LabError("Conexão ou protocolo MCP indisponível.") from None
