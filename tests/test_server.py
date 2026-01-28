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
    tools = await server.get_tools()
    tool_names = set(tools.keys())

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
