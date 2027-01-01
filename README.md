# CourtListener MCP Server

An MCP (Model Context Protocol) server that provides access to the [CourtListener](https://www.courtlistener.com/) legal research API. Built with [FastMCP](https://github.com/jlowin/fastmcp).

## What This Server Does

This server exposes CourtListener's legal research capabilities through MCP, allowing AI assistants like Claude to:

- **Search** legal opinions, dockets, and other legal documents
- **Retrieve dockets** (case information and filings)
- **Access opinions** from federal and state courts
- **Look up court information**
- **Find judges and legal professionals**
- **Explore opinion clusters** (related opinions grouped together)
- **Normalize citations** to standard formats

## Installation

### Using uvx (recommended)

```bash
uvx --from git+https://github.com/L235/courtlistener-mcp courtlistener-mcp
```

### Using pip

```bash
pip install git+https://github.com/L235/courtlistener-mcp
```

### Development Installation

```bash
git clone https://github.com/L235/courtlistener-mcp
cd courtlistener-mcp
uv pip install -e ".[dev]"
```

## Configuration

### Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `COURTLISTENER_API_TOKEN` | Yes | - | Your CourtListener API token |
| `COURTLISTENER_BASE_URL` | No | `https://www.courtlistener.com/api/rest/v4` | API base URL |
| `MCP_SERVER_NAME` | No | `courtlistener` | Server name for MCP |
| `MCP_TRANSPORT` | No | `stdio` | `stdio` for local clients, `http` to serve over the network |
| `MCP_SECRET` | With `http` | - | Endpoint is `/<MCP_SECRET>/mcp`; at least 32 URL-safe characters |
| `HOST` / `PORT` | No | `0.0.0.0` / `8000` | HTTP bind address and port |

### Getting an API Token

1. Create an account at [CourtListener](https://www.courtlistener.com/sign-in/)
2. Go to your [profile settings](https://www.courtlistener.com/profile/)
3. Generate an API token

## Claude Desktop Configuration

Add this to your Claude Desktop configuration file:

**macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
**Windows**: `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "courtlistener": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/L235/courtlistener-mcp", "courtlistener-mcp"],
      "env": {
        "COURTLISTENER_API_TOKEN": "your-token-here"
      }
    }
  }
}
```

## Remote Hosting (Railway)

With `MCP_TRANSPORT=http` the server speaks streamable HTTP (stateless) at
`/<MCP_SECRET>/mcp`, plus an unauthenticated `GET /health`. Every other path
returns 404. The secret path is the only access control: anyone with the URL
can spend your CourtListener rate limit, so generate it with
`openssl rand -hex 32` and treat the URL as a credential. The server keeps
the secret out of its logs (no access log, no startup URL line).

`railway.json` builds from the `Dockerfile` (which sets `MCP_TRANSPORT=http`) and
configures the health check. On the Railway
service, set `COURTLISTENER_API_TOKEN` and `MCP_SECRET` (Railway supplies
`PORT`), generate a domain, then add
`https://<domain>/<MCP_SECRET>/mcp` as a remote MCP server / custom connector.

In HTTP mode every log line is one JSON object on stdout (`jsonlog.py`), which
Railway reads: `level` sets the colour and level filter, the other keys are
filters. `@event:mcp_tool` is one line per tool call with `tool`, `ms` and
`outcome`: `ok`, `refused` (CourtListener answered 4xx, at warn) or `failed`
(at error). Tool arguments and results are not logged, and the secret and API
token are masked if they ever reach a line.

## Available Tools

| Tool | Description |
|------|-------------|
| `search` | Universal search across all CourtListener data |
| `list_dockets` | List/search case dockets |
| `get_docket` | Get a specific docket by ID |
| `list_opinions` | List/search legal opinions |
| `get_opinion` | Get a specific opinion by ID |
| `list_courts` | List all courts |
| `get_court` | Get court details by ID |
| `list_people` | List/search judges and legal professionals |
| `get_person` | Get person details by ID |
| `list_clusters` | List opinion clusters |
| `get_cluster` | Get cluster details by ID |
| `citation_lookup` | Normalize and look up citations |

## Example Queries

Once configured, you can ask Claude questions like:

- "Search for Supreme Court opinions about free speech from 2020"
- "Find the docket for case number 22-123 in the Southern District of New York"
- "Look up the citation 410 U.S. 113"
- "Find opinions written by Justice Ginsburg"
- "Search for bankruptcy cases filed in California"
- "Get information about the 9th Circuit Court of Appeals"

## Testing

```bash
# Install dev dependencies
uv pip install -e ".[dev]"

# Run tests
pytest
```

## Testing with MCP Inspector

```bash
npx @modelcontextprotocol/inspector uvx --from git+https://github.com/L235/courtlistener-mcp courtlistener-mcp
```

## License

MIT
