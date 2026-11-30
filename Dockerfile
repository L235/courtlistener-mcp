FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

# Railway supplies PORT; MCP_SECRET and COURTLISTENER_API_TOKEN come from service variables.
ENV MCP_TRANSPORT=http PYTHONUNBUFFERED=1
CMD ["courtlistener-mcp"]
