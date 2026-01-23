from typing import Optional, Any

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from mcp.types import CallToolResult, TextContent, GetPromptResult, ReadResourceResult, Resource, TextResourceContents, BlobResourceContents, Prompt
from pydantic import AnyUrl


class MCPClient:
    """Handles MCP server connection and tool execution"""

    def __init__(self, mcp_server_url: str) -> None:
        self.mcp_server_url = mcp_server_url
        self.session: Optional[ClientSession] = None
        self._streams_context = None
        self._session_context = None

    async def __aenter__(self):
        # Step 1: Create HTTP transport for MCP server
        # streamablehttp_client creates an HTTP-based transport for MCP protocol
        self._streams_context = streamablehttp_client(self.mcp_server_url)
        
        # Step 2: Open HTTP connection (asynchronously)
        # __aenter__() opens the connection and returns read/write streams
        read_stream, write_stream, _ = await self._streams_context.__aenter__()
        
        # Step 3: Create MCP session
        # ClientSession manages MCP protocol communication using the streams
        self._session_context = ClientSession(read_stream, write_stream)
        
        # Step 4: Open MCP session (asynchronously)
        # This establishes the active session for communicating with MCP server
        self.session = await self._session_context.__aenter__()
        
        # Step 5: Initialize MCP protocol
        # initialize() sends client info to server and receives server capabilities
        init_result = await self.session.initialize()
        print(f"MCP Server initialized: {init_result}")
        
        # Step 6: Return self for use in 'async with' block
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        # Shutdown method - closes resources in reverse order of opening
        
        # Close session if it exists
        # This sends close message to server
        if self.session and self._session_context:
            await self._session_context.__aexit__(exc_type, exc_val, exc_tb)
        
        # Close HTTP connection if it exists
        # This closes the TCP connection to server
        if self._streams_context:
            await self._streams_context.__aexit__(exc_type, exc_val, exc_tb)

    async def get_tools(self) -> list[dict[str, Any]]:
        """Get available tools from MCP server"""
        if not self.session:
            raise RuntimeError("MCP client not connected. Call connect() first.")
        
        # Step 1: Request list of tools from server
        # list_tools() is an MCP protocol method that returns all available tools
        tools = await self.session.list_tools()
        
        # Step 2: Convert tools to OpenAI API format
        # OpenAI API expects a list of dicts with specific structure:
        # {
        #   "type": "function",
        #   "function": {
        #     "name": "function_name",
        #     "description": "description",
        #     "parameters": {...}  # JSON Schema for parameters
        #   }
        # }
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.inputSchema
                }
            }
            for tool in tools.tools  # List comprehension to create list of dicts
        ]

    async def call_tool(self, tool_name: str, tool_args: dict[str, Any]) -> Any:
        """Call a specific tool on the MCP server"""
        if not self.session:
            raise RuntimeError("MCP client not connected. Call connect() first.")

        # Step 1: Call tool on server
        # call_tool() is an MCP protocol method for invoking a tool
        # tool_result contains the execution result
        tool_result: CallToolResult = await self.session.call_tool(tool_name, tool_args)
        
        # Step 2: Extract content from result
        # content is a list of result elements (usually one element)
        # [0] - get first element
        content = tool_result.content[0]
        
        # Step 3: Print result for debugging
        print(f"    ⚙️: {content}\n")
        
        # Step 4: Handle result based on type
        # TextContent is a text result (string)
        # If it's text, return text, otherwise return the object itself
        if isinstance(content, TextContent):
            return content.text
        else:
            return content

    async def get_resources(self) -> list[Resource]:
        """Get available resources from MCP server"""
        if not self.session:
            raise RuntimeError("MCP client not connected.")
        
        try:
            # Request list of resources from server
            # list_resources() is an async method that returns available resources
            resources_result = await self.session.list_resources()
            return resources_result.resources
        except Exception as e:
            # If server doesn't support resources, just print error
            # and return empty list (this is normal for some servers like fetch MCP)
            print(f"Error getting resources: {e}")
            return []

    async def get_resource(self, uri: AnyUrl) -> str:
        """Get specific resource content"""
        if not self.session:
            raise RuntimeError("MCP client not connected.")

        # Step 1: Request resource by URI
        # read_resource() is an MCP protocol method for reading a resource
        resource_result: ReadResourceResult = await self.session.read_resource(uri)
        
        # Step 2: Extract contents (usually one element)
        resource_contents = resource_result.contents[0]
        
        # Step 3: Handle based on content type
        # TextResourceContents - text data (e.g., JSON, XML)
        # BlobResourceContents - binary data (e.g., images, PDF)
        if isinstance(resource_contents, TextResourceContents):
            return resource_contents.text
        elif isinstance(resource_contents, BlobResourceContents):
            # blob is bytes, for images this is PNG/JPG data
            return resource_contents.blob
        else:
            return str(resource_contents)

    async def get_prompts(self) -> list[Prompt]:
        """Get available prompts from MCP server"""
        if not self.session:
            raise RuntimeError("MCP client not connected.")
        
        try:
            # Request list of prompts from server
            # list_prompts() is an async method that returns available prompts
            prompts_result = await self.session.list_prompts()
            return prompts_result.prompts
        except Exception as e:
            # If server doesn't support prompts, print error and return empty list
            # (e.g., fetch MCP server doesn't have prompts)
            print(f"Error getting prompts: {e}")
            return []

    async def get_prompt(self, name: str) -> str:
        """Get specific prompt content"""
        if not self.session:
            raise RuntimeError("MCP client not connected.")
        
        # Step 1: Request prompt by name
        # get_prompt() is an MCP protocol method for getting a prompt
        # arguments={} - empty arguments (prompts can be parameterized)
        prompt_result: GetPromptResult = await self.session.get_prompt(name, arguments={})
        
        # Step 2: Create variable for combined content
        combined_content = ""
        
        # Step 3: Combine all prompt messages
        # Prompt can contain multiple messages (e.g., instructions + examples)
        for message in prompt_result.messages:
            # Check if message has content attribute
            if hasattr(message, 'content'):
                # If content is TextContent (object with text)
                if isinstance(message.content, TextContent):
                    combined_content += message.content.text + "\n"
                # If content is just a string
                elif isinstance(message.content, str):
                    combined_content += message.content + "\n"
        
        # Step 4: Return combined content
        return combined_content
