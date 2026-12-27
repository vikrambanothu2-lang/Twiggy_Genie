import os
from mcp_server import mcp

if __name__ == "__main__":
    mcp.settings.host = "127.0.0.1"
    mcp.settings.port = int(os.getenv("MCP_PORT", "8002"))
    print("Twiggy Genie website MCP server:", mcp.settings.port)
    mcp.run(transport="streamable-http")
