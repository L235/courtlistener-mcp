"""FastMCP server for CourtListener API."""

import logging
import re
import sys
import time
from typing import Any

import httpx
from fastmcp import FastMCP
from fastmcp.server.middleware import Middleware
from starlette.requests import Request
from starlette.responses import PlainTextResponse

from . import jsonlog
from .config import get_settings

log = logging.getLogger("courtlistener_mcp")


class ToolLog(Middleware):
    """One log line per tool call: name, time and outcome. Never the arguments or the results."""

    async def on_call_tool(self, context, call_next):
        tool = str(getattr(context.message, "name", "?"))[:80]
        started = time.monotonic()
        try:
            result = await call_next(context)
        except Exception as error:
            status = jsonlog.http_status(error)
            # CourtListener refusing a request (bad ID, bad filter) is the caller's problem: warn.
            # Anything else (CourtListener down, a bug here) is an error.
            refused = status is not None and 400 <= status < 500
            log.log(logging.WARNING if refused else logging.ERROR,
                    f"Tool {tool} {'refused by CourtListener' if refused else 'failed'}",
                    exc_info=error, extra={"event": "mcp_tool", "tool": tool, "outcome": "refused" if refused else "failed",
                                           "ms": round((time.monotonic() - started) * 1000)})
            raise
        log.info(f"Tool {tool} done", extra={"event": "mcp_tool", "tool": tool, "outcome": "ok",
                                              "ms": round((time.monotonic() - started) * 1000)})
        return result


def create_server() -> FastMCP:
    """Create and configure the FastMCP server."""
    settings = get_settings()

    mcp = FastMCP(name=settings.mcp_server_name)
    mcp.add_middleware(ToolLog())

    # Create HTTP client with authentication
    client = httpx.AsyncClient(
        base_url=settings.courtlistener_base_url,
        headers=settings.auth_header,
        timeout=30.0,
    )

    @mcp.tool()
    async def search(
        q: str | None = None,
        type: str | None = None,
        court: str | None = None,
        filed_after: str | None = None,
        filed_before: str | None = None,
        page: int = 1,
    ) -> dict[str, Any]:
        """
        Universal search across CourtListener data.

        Args:
            q: Search query string
            type: Type of record to search (o=opinions, r=recap/dockets, oa=oral arguments, p=people)
            court: Court ID to filter by (e.g., 'scotus', 'ca9')
            filed_after: Filter results filed after this date (YYYY-MM-DD)
            filed_before: Filter results filed before this date (YYYY-MM-DD)
            page: Page number for pagination
        """
        params = {"page": page}
        if q:
            params["q"] = q
        if type:
            params["type"] = type
        if court:
            params["court"] = court
        if filed_after:
            params["filed_after"] = filed_after
        if filed_before:
            params["filed_before"] = filed_before

        response = await client.get("/search/", params=params)
        response.raise_for_status()
        return response.json()

    @mcp.tool()
    async def list_dockets(
        court: str | None = None,
        case_name: str | None = None,
        docket_number: str | None = None,
        page: int = 1,
    ) -> dict[str, Any]:
        """
        List and search case dockets.

        Args:
            court: Court ID to filter by
            case_name: Filter by case name (partial match)
            docket_number: Filter by docket number
            page: Page number for pagination
        """
        params = {"page": page}
        if court:
            params["court"] = court
        if case_name:
            params["case_name__icontains"] = case_name
        if docket_number:
            params["docket_number"] = docket_number

        response = await client.get("/dockets/", params=params)
        response.raise_for_status()
        return response.json()

    @mcp.tool()
    async def get_docket(id: int) -> dict[str, Any]:
        """
        Get a specific docket by ID.

        Args:
            id: The docket ID
        """
        response = await client.get(f"/dockets/{id}/")
        response.raise_for_status()
        return response.json()

    @mcp.tool()
    async def list_opinions(
        cluster: int | None = None,
        court: str | None = None,
        judge: str | None = None,
        page: int = 1,
    ) -> dict[str, Any]:
        """
        List and search legal opinions.

        Args:
            cluster: Filter by opinion cluster ID
            court: Court ID to filter by
            judge: Filter by judge name
            page: Page number for pagination
        """
        params = {"page": page}
        if cluster:
            params["cluster"] = cluster
        if court:
            params["cluster__docket__court"] = court
        if judge:
            params["author__name_full__icontains"] = judge

        response = await client.get("/opinions/", params=params)
        response.raise_for_status()
        return response.json()

    @mcp.tool()
    async def get_opinion(id: int) -> dict[str, Any]:
        """
        Get a specific opinion by ID.

        Args:
            id: The opinion ID
        """
        response = await client.get(f"/opinions/{id}/")
        response.raise_for_status()
        return response.json()

    @mcp.tool()
    async def list_courts(page: int = 1) -> dict[str, Any]:
        """
        List all courts.

        Args:
            page: Page number for pagination
        """
        response = await client.get("/courts/", params={"page": page})
        response.raise_for_status()
        return response.json()

    @mcp.tool()
    async def get_court(id: str) -> dict[str, Any]:
        """
        Get court details by ID.

        Args:
            id: The court ID (e.g., 'scotus', 'ca9', 'nysd')
        """
        response = await client.get(f"/courts/{id}/")
        response.raise_for_status()
        return response.json()

    @mcp.tool()
    async def list_people(
        name: str | None = None,
        court: str | None = None,
        position_type: str | None = None,
        page: int = 1,
    ) -> dict[str, Any]:
        """
        List and search judges and legal professionals.

        Args:
            name: Filter by name (partial match)
            court: Filter by court ID
            position_type: Filter by position type (e.g., 'jud' for judge)
            page: Page number for pagination
        """
        params = {"page": page}
        if name:
            params["name_full__icontains"] = name
        if court:
            params["positions__court"] = court
        if position_type:
            params["positions__position_type"] = position_type

        response = await client.get("/people/", params=params)
        response.raise_for_status()
        return response.json()

    @mcp.tool()
    async def get_person(id: int) -> dict[str, Any]:
        """
        Get person details by ID.

        Args:
            id: The person ID
        """
        response = await client.get(f"/people/{id}/")
        response.raise_for_status()
        return response.json()

    @mcp.tool()
    async def list_clusters(
        court: str | None = None,
        judge: str | None = None,
        citation: str | None = None,
        page: int = 1,
    ) -> dict[str, Any]:
        """
        List opinion clusters (groups of related opinions).

        Args:
            court: Filter by court ID
            judge: Filter by judge name
            citation: Filter by citation string
            page: Page number for pagination
        """
        params = {"page": page}
        if court:
            params["docket__court"] = court
        if judge:
            params["judges__icontains"] = judge
        if citation:
            params["citation"] = citation

        response = await client.get("/clusters/", params=params)
        response.raise_for_status()
        return response.json()

    @mcp.tool()
    async def get_cluster(id: int) -> dict[str, Any]:
        """
        Get opinion cluster details by ID.

        Args:
            id: The cluster ID
        """
        response = await client.get(f"/clusters/{id}/")
        response.raise_for_status()
        return response.json()

    @mcp.tool()
    async def citation_lookup(citation: str) -> list[dict[str, Any]]:
        """
        Look up and normalize a legal citation.

        Args:
            citation: The citation string to look up (e.g., '410 U.S. 113', '347 U.S. 483')
        """
        # The API only accepts POST, with the citation(s) in a "text" form field.
        response = await client.post("/citation-lookup/", data={"text": citation})
        response.raise_for_status()
        return response.json()

    @mcp.custom_route("/health", methods=["GET"])
    async def health(_: Request) -> PlainTextResponse:
        return PlainTextResponse("ok")

    return mcp


# Global server instance - lazy initialization
_mcp: FastMCP | None = None


def get_mcp() -> FastMCP:
    """Get or create the MCP server instance."""
    global _mcp
    if _mcp is None:
        _mcp = create_server()
    return _mcp


def quiet_fastmcp_tool_errors() -> None:
    """FastMCP logs every failed tool call at ERROR, even a 404 for a wrong ID. ToolLog already logs
    each failure at the right level, so drop FastMCP's copy."""
    logging.getLogger("fastmcp.server.server").addFilter(
        lambda record: not record.getMessage().startswith("Error calling tool"))


def run_http() -> None:
    """Serve over streamable HTTP at /<MCP_SECRET>/mcp (e.g. on Railway).

    The secret path is the only access control, so it must be long and
    random, and it must never be logged: uvicorn's access log and FastMCP's
    startup line (which prints the full path) are both bypassed here.
    """
    import uvicorn

    settings = get_settings()
    secret = settings.mcp_secret or ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,}", secret):
        sys.exit("MCP_SECRET must be set: at least 32 URL-safe characters (openssl rand -hex 32)")

    # JSON lines on stdout that Railway can read; the secret and API token are masked if they appear.
    jsonlog.setup(secrets=[secret, settings.courtlistener_api_token])
    quiet_fastmcp_tool_errors()
    jsonlog.startup(log, port=settings.port, api_token_set=bool(settings.courtlistener_api_token))

    # Stateless: no in-memory sessions, so restarts and sleeping lose nothing.
    app = get_mcp().http_app(path=f"/{secret}/mcp", stateless_http=True)
    # log_config=None keeps uvicorn's own lines in the JSON format instead of plain stderr.
    uvicorn.run(app, host=settings.host, port=settings.port, access_log=False, lifespan="on", log_config=None)


def main() -> None:
    """Entry point: stdio by default, HTTP when MCP_TRANSPORT=http."""
    if get_settings().mcp_transport == "http":
        run_http()
    else:
        get_mcp().run()


if __name__ == "__main__":
    main()
