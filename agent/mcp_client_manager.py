from typing import Any, Optional
from contextlib import AsyncExitStack
from pydantic import AnyUrl
from mcp.types import Resource, Prompt

from agent.mcp_client import MCPClient


class MCPClientManager:
    """Manages multiple MCP clients and routes tool calls"""

    def __init__(self):
        self.clients: dict[str, MCPClient] = {}
        self.tool_to_client: dict[str, str] = {}
        self.tools: list[dict[str, Any]] = []
        self.exit_stack = AsyncExitStack()

    async def add_client(self, name: str, url: str) -> list[dict[str, Any]]:
        """Add a new MCP client and register its tools"""
        client = MCPClient(url)
        # Use exit_stack to manage context
        await self.exit_stack.enter_async_context(client)
        self.clients[name] = client
        
        try:
            tools = await client.get_tools()
            self.tools.extend(tools)
            
            for tool in tools:
                tool_name = tool['function']['name']
                self.tool_to_client[tool_name] = name
                
            print(f"✅ Added client '{name}' with {len(tools)} tools")
            return tools
        except Exception as e:
            print(f"❌ Failed to get tools from client '{name}': {e}")
            return []

    async def call_tool(self, tool_name: str, tool_args: dict[str, Any]) -> Any:
        """Route tool call to the appropriate client"""
        client_name = self.tool_to_client.get(tool_name)
        if not client_name:
            raise ValueError(f"Unknown tool: {tool_name}")
            
        client = self.clients.get(client_name)
        if not client:
            raise RuntimeError(f"Client '{client_name}' not found")
            
        return await client.call_tool(tool_name, tool_args)

    async def get_all_resources(self) -> list[Resource]:
        """Get resources from all clients"""
        all_resources = []
        for name, client in self.clients.items():
            try:
                resources = await client.get_resources()
                all_resources.extend(resources)
            except Exception as e:
                print(f"⚠️ Could not get resources from '{name}': {e}")
        return all_resources

    async def get_resource(self, uri: AnyUrl) -> str:
        """Get resource content from the first client that has it"""
        # This is a simplification. Ideally we should know which client owns the resource.
        # But resources are identified by URI, so we can try all clients.
        for name, client in self.clients.items():
            try:
                return await client.get_resource(uri)
            except Exception:
                continue
        raise ValueError(f"Resource not found: {uri}")

    async def get_all_prompts(self) -> list[Prompt]:
        """Get prompts from all clients"""
        all_prompts = []
        for name, client in self.clients.items():
            try:
                prompts = await client.get_prompts()
                all_prompts.extend(prompts)
            except Exception as e:
                print(f"⚠️ Could not get prompts from '{name}': {e}")
        return all_prompts

    async def get_prompt(self, name: str) -> str:
        """Get prompt content from the first client that has it"""
        for client_name, client in self.clients.items():
            try:
                return await client.get_prompt(name)
            except Exception:
                continue
        raise ValueError(f"Prompt not found: {name}")

    async def close(self):
        """Close all clients"""
        await self.exit_stack.aclose()
