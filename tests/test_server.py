"""Tests for CourtListener MCP server."""

import os
from unittest.mock import patch

import pytest


@pytest.fixture
def mock_env():
    """Set up environment variables for testing."""
    with patch.dict(os.environ, {"COURTLISTENER_API_TOKEN": "test-token-12345"}):
        yield


def test_server_initializes(mock_env):
    """Test that the server initializes without error."""
    from courtlistener_mcp.server import create_server

    server = create_server()
    assert server is not None
    assert server.name == "courtlistener"


async def test_expected_tools_registered(mock_env):
    """Test that expected tools are registered."""
    from courtlistener_mcp.server import create_server

    server = create_server()

    # Get registered tool names
    tools = await server.list_tools()
    tool_names = {tool.name for tool in tools}

    # Expected tools
    expected_tools = [
        "search",
        "list_dockets",
        "get_docket",
        "list_opinions",
        "get_opinion",
        "list_courts",
        "get_court",
        "list_people",
        "get_person",
        "list_clusters",
        "get_cluster",
        "citation_lookup",
    ]

    for tool in expected_tools:
        assert tool in tool_names, f"Tool '{tool}' not found in registered tools"


def test_config_settings(mock_env):
    """Test configuration settings."""
    from courtlistener_mcp.config import get_settings

    settings = get_settings()

    assert settings.courtlistener_api_token == "test-token-12345"
    assert settings.courtlistener_base_url == "https://www.courtlistener.com/api/rest/v4"
    assert settings.mcp_server_name == "courtlistener"
    assert settings.auth_header == {"Authorization": "Token test-token-12345"}


def test_config_custom_values():
    """Test configuration with custom values."""
    with patch.dict(
        os.environ,
        {
            "COURTLISTENER_API_TOKEN": "custom-token",
            "COURTLISTENER_BASE_URL": "https://custom.example.com/api",
            "MCP_SERVER_NAME": "custom-server",
        },
    ):
        from courtlistener_mcp.config import Settings

        settings = Settings()

        assert settings.courtlistener_api_token == "custom-token"
        assert settings.courtlistener_base_url == "https://custom.example.com/api"
        assert settings.mcp_server_name == "custom-server"


SECRET = "s" * 40
INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "0"},
    },
}
MCP_HEADERS = {"Accept": "application/json, text/event-stream"}


def test_http_routes_only_expose_secret_path(mock_env):
    """Health is public; the MCP endpoint answers only under the secret path."""
    from starlette.testclient import TestClient

    from courtlistener_mcp.server import create_server

    app = create_server().http_app(path=f"/{SECRET}/mcp", stateless_http=True)
    with TestClient(app) as client:
        assert client.get("/health").text == "ok"
        assert client.post("/mcp", json=INIT, headers=MCP_HEADERS).status_code == 404
        response = client.post(f"/{SECRET}/mcp", json=INIT, headers=MCP_HEADERS)
        assert response.status_code == 200
        assert "courtlistener" in response.text


@pytest.mark.parametrize("secret", [None, "short", "x" * 31, "has/slash" + "x" * 32])
def test_http_mode_rejects_weak_secret(mock_env, secret):
    """HTTP mode refuses to start without a long URL-safe secret."""
    from courtlistener_mcp import server

    env = {"MCP_TRANSPORT": "http"}
    if secret is not None:
        env["MCP_SECRET"] = secret
    with patch.dict(os.environ, env), pytest.raises(SystemExit) as exc:
        server.main()
    assert "MCP_SECRET" in str(exc.value)


def test_tool_calls_are_logged_as_json_without_arguments(mock_env):
    """Each tool call logs one JSON line with its name, time and outcome; a 404 from CourtListener is a warning."""
    import io
    import json

    import httpx
    from starlette.testclient import TestClient

    from courtlistener_mcp import jsonlog, server
    from courtlistener_mcp.server import create_server

    def courtlistener(request):
        return httpx.Response(404 if "/dockets/" in request.url.path else 200, json={"results": []})

    buf = io.StringIO()
    jsonlog.setup(stream=buf, secrets=[SECRET])
    server.quiet_fastmcp_tool_errors()
    real_client = httpx.AsyncClient
    with patch("httpx.AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(courtlistener), **kw)):
        app = create_server().http_app(path=f"/{SECRET}/mcp", stateless_http=True)
    with TestClient(app) as client:
        for name, args in [("search", {"q": "private words"}), ("get_docket", {"id": 7})]:
            call = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": name, "arguments": args}}
            client.post(f"/{SECRET}/mcp", json=call, headers=MCP_HEADERS)
    lines = [json.loads(line) for line in buf.getvalue().splitlines()]
    tools = [line for line in lines if line.get("event") == "mcp_tool"]
    assert [(t["level"], t["tool"], t["outcome"]) for t in tools] == [("info", "search", "ok"), ("warn", "get_docket", "refused")]
    assert tools[1]["http_status"] == 404 and isinstance(tools[0]["ms"], int)
    assert "private words" not in buf.getvalue() and SECRET not in buf.getvalue()
    assert not [line for line in lines if line["level"] == "error"]  # FastMCP's own copy is dropped
