"""Configuration settings for CourtListener MCP server."""

from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Server configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    courtlistener_api_token: str
    """Required API token for CourtListener authentication."""

    courtlistener_base_url: str = "https://www.courtlistener.com/api/rest/v4"
    """Base URL for CourtListener API. Defaults to production."""

    mcp_server_name: str = "courtlistener"
    """Name for the MCP server. Defaults to 'courtlistener'."""

    mcp_transport: Literal["stdio", "http"] = "stdio"
    """'stdio' for local clients; 'http' to serve over the network."""

    mcp_secret: str | None = None
    """HTTP only: the endpoint is /<MCP_SECRET>/mcp. Required for 'http'."""

    host: str = "0.0.0.0"
    """HTTP only: bind address."""

    port: int = 8000
    """HTTP only: listen port (Railway sets PORT)."""

    @property
    def openapi_spec_url(self) -> str:
        """URL for the OpenAPI specification."""
        return f"{self.courtlistener_base_url}/openapi.json"

    @property
    def auth_header(self) -> dict[str, str]:
        """Authorization header for API requests."""
        return {"Authorization": f"Token {self.courtlistener_api_token}"}


def get_settings() -> Settings:
    """Load and return settings from environment."""
    return Settings()
