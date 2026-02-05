import asyncio
import os

from agent.mcp_client import MCPClient
from agent.dial_client import DialClient
from agent.models.message import Message, Role
from agent.prompts import SYSTEM_PROMPT_SEARCH

async def main():
    api_key = os.getenv("DIAL_API_KEY")
    if not api_key:
        print("Error: DIAL_API_KEY is not set. Set it with: export DIAL_API_KEY='your-key'")
        return

    # 1. MCP client connects to DuckDuckGo server via Docker stdio
    async with MCPClient(docker_image="mcp/duckduckgo:latest") as mcp_client:
        # 2. Fetch tools from MCP server for the LLM
        tools = await mcp_client.get_tools()
        print("Available MCP tools:", [t["function"]["name"] for t in tools])

        # 3. DIAL client: EPAM proxy + tools + MCP for execution
        dial = DialClient(
            api_key=api_key,
            endpoint="https://ai-proxy.lab.epam.com",
            tools=tools,
            mcp_client=mcp_client,
        )

        # 4. Message history with system prompt (search assistant: uses DuckDuckGo tools)
        messages: list[Message] = [
            Message(role=Role.SYSTEM, content=SYSTEM_PROMPT_SEARCH),
        ]

        # 5. Console chat loop
        print("Chat (type 'exit' or 'quit' to end).\n")
        while True:
            try:
                user_input = input("You: ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not user_input:
                continue
            if user_input.lower() in ("exit", "quit"):
                print("Bye.")
                break

            messages.append(Message(role=Role.USER, content=user_input))
            try:
                ai_message = await dial.get_completion(messages)
                messages.append(ai_message)
            except Exception as e:
                print(f"Error: {e}\n")


if __name__ == "__main__":
    asyncio.run(main())