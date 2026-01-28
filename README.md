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
