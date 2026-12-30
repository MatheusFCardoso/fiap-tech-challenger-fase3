"""Internal Streamable HTTP entry point for the DM2 Clinical Assistant."""
from contextlib import asynccontextmanager

from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from starlette.applications import Starlette
from starlette.routing import Mount

from clinical_mcp.server import server

manager = StreamableHTTPSessionManager(app=server, stateless=True, json_response=True)


@asynccontextmanager
async def lifespan(app):
    async with manager.run():
        yield


app = Starlette(routes=[Mount("/mcp", app=manager.handle_request)], lifespan=lifespan)
