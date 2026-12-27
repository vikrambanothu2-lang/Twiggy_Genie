
import asyncio
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def main():
    url = "http://127.0.0.1:8001/mcp"

    async with streamable_http_client(url) as streams:
        read_stream, write_stream, _ = streams

        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            result = await session.list_tools()

            print("\nTWIGGY GENIE MCP TOOLS")
            print("----------------------")

            for tool in result.tools:
                print("-", tool.name)

            print("\nTotal tools:", len(result.tools))


if __name__ == "__main__":
    asyncio.run(main())
