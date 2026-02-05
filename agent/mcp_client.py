from typing import Optional, Any

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.types import CallToolResult, TextContent, Resource, Prompt


class MCPClient:
    """Handles MCP server connection and tool execution via stdio"""

    def __init__(self, docker_image: str) -> None:
        self.docker_image = docker_image
        self.session: Optional[ClientSession] = None
        self._stdio_context = None
        self._session_context = None
        self._process = None

    async def __aenter__(self):
        # 1. Create StdioServerParameters: docker run --rm -i <image>
        server_params = StdioServerParameters(
            command="docker",
            args=["run", "--rm", "-i", self.docker_image],
        )
        # 2. stdio_client spawns the process and yields read/write streams
        self._stdio_context = stdio_client(server_params)
        read_stream, write_stream = await self._stdio_context.__aenter__()
        # 3. ClientSession talks JSON-RPC over these streams
        self._session_context = ClientSession(read_stream, write_stream)
        self.session = await self._session_context.__aenter__()
        # 4. MCP handshake: negotiate protocol version and capabilities
        print("Initializing MCP session...")
        init_result = await self.session.initialize()
        print(f"Capabilities: {init_result.model_dump_json(indent=2)}")
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        # Close in reverse order; swallow cleanup errors so the original exception
        # (e.g. missing credentials) is what the user sees, not anyio task errors.
        if self.session is not None and self._session_context is not None:
            try:
                await self._session_context.__aexit__(exc_type, exc_val, exc_tb)
            except Exception as e:
                print(f"Warning: error closing MCP session: {e}", flush=True)
            self._session_context = None
            self.session = None
        if self._stdio_context is not None:
            try:
                await self._stdio_context.__aexit__(exc_type, exc_val, exc_tb)
            except Exception as e:
                print(f"Warning: error closing stdio transport: {e}", flush=True)
            self._stdio_context = None
        return False  # re-raise original exception if any

    async def get_tools(self) -> list[dict[str, Any]]:
        """Get available tools from MCP server"""
        if not self.session:
            raise RuntimeError("MCP client not connected. Call connect() first.")

        tools_result = await self.session.list_tools()
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description or "",
                    "parameters": getattr(tool, "inputSchema", None) or {},
                },
            }
            for tool in tools_result.tools
        ]

    async def call_tool(self, tool_name: str, tool_args: dict[str, Any]) -> Any:
        """Call a specific tool on the MCP server"""
        if not self.session:
            raise RuntimeError("MCP client not connected. Call connect() first.")

        print(f"    🔧 Calling `{tool_name}` with {tool_args}")
        tool_result: CallToolResult = await self.session.call_tool(tool_name, tool_args)
        content = tool_result.content[0] if tool_result.content else None
        print(f"    ⚙️: {content}\n")
        if content is None:
            return None
        if isinstance(content, TextContent):
            return content.text
        return content

    async def get_resources(self) -> list[Resource]:
        """Get available resources from MCP server"""
        if not self.session:
            raise RuntimeError("MCP client not connected.")
        try:
            result = await self.session.list_resources()
            return list(result.resources)
        except Exception as e:
            print(f"list_resources error: {e}")
            return []

    async def get_prompts(self) -> list[Prompt]:
        """Get available prompts from MCP server"""
        if not self.session:
            raise RuntimeError("MCP client not connected.")

        try:
            result = await self.session.list_prompts()
            return list(result.prompts)
        except Exception as e:
            print(f"list_prompts error: {e}")
            return []
