import asyncio
import os

from agent.mcp_client_manager import MCPClientManager
from agent.dial_client import DialClient
from agent.models.message import Message, Role
from agent.prompts import SYSTEM_PROMPT


# https://remote.mcpservers.org/fetch/mcp
# Pay attention that `fetch` doesn't have resources and prompts

async def main():
    # Step 1: Initialize MCP Client Manager
    mcp_manager = MCPClientManager()
    
    try:
        # Step 2: Connect to MCP servers
        print("🔌 Connecting to MCP servers...")
        
        # Connect to Users Management Server
        await mcp_manager.add_client("users", "http://localhost:8005/mcp")
        
        # Connect to Fetch Server
        await mcp_manager.add_client("fetch", "https://remote.mcpservers.org/fetch/mcp")
        
        print("✅ Connected to all MCP Servers\n")
        
        # Step 3: Get available resources
        # Resources - static data (files, images, etc.)
        resources = await mcp_manager.get_all_resources()
        print(f"📦 Available Resources ({len(resources)}):")
        for resource in resources:
            print(f"  - {resource.uri} ({resource.mimeType})")
        print()
        
        # Step 4: Get available tools
        # Tools - functions that AI can call
        # These tools will be passed to AI model so it knows what it can do
        # Note: tools are already collected in mcp_manager.tools during add_client
        print(f"🔧 Available Tools ({len(mcp_manager.tools)}):")
        for tool in mcp_manager.tools:
            print(f"  - {tool['function']['name']}: {tool['function']['description']}")
        print()
        
        # Step 5: Create DialClient
        # DialClient - class for working with AI model
        # Sends requests to Azure OpenAI and processes responses
        dial_client = DialClient(
            api_key=os.getenv("DIAL_API_KEY"),  # API key from environment variable
            endpoint="https://ai-proxy.lab.epam.com",  # Azure OpenAI endpoint URL
            tools=mcp_manager.tools,  # Tools that AI can use
            mcp_manager=mcp_manager  # Manager for executing tools
        )
        
        # Step 6: Initialize message history
        # Message history - conversation context
        # AI model uses history to understand context of previous messages
        messages = [
            # System prompt - instructions for AI that define its behavior
            # Sent first and defines AI agent's role
            Message(role=Role.SYSTEM, content=SYSTEM_PROMPT)
        ]
        
        # Step 7: Load prompts from MCP servers
        # Prompts - additional instructions from MCP servers
        # Help AI better understand how to use tools
        prompts = await mcp_manager.get_all_prompts()
        if prompts:
            print(f"📝 Loading {len(prompts)} prompts from MCP servers...")
            for prompt in prompts:
                try:
                    # Get prompt content
                    prompt_content = await mcp_manager.get_prompt(prompt.name)
                    # Add as user message (User message)
                    # Helps AI better understand context of working with tools
                    messages.append(Message(role=Role.USER, content=prompt_content))
                except Exception as e:
                    print(f"⚠️ Failed to load prompt '{prompt.name}': {e}")
            print()
        
        # Step 8: Start interactive chat
        print("💬 Chat started! Type 'exit' or 'quit' to end the conversation.\n")
        
        # Infinite loop for chat
        while True:
            # Get user input
            user_input = input("👤: ").strip()
            
            # Check exit commands
            if user_input.lower() in ['exit', 'quit', 'q']:
                print("\n👋 Goodbye!")
                break
            
            # Skip empty messages
            if not user_input:
                continue
            
            # Add user message to history
            # Important: history is preserved between requests
            # This allows AI to remember context of entire conversation
            messages.append(Message(role=Role.USER, content=user_input))
            
            # Get AI response
            # get_completion() - main method of DialClient
            # It:
            #   1. Sends request to AI model
            #   2. If AI wants to call tool - calls it through MCP manager
            #   3. Adds tool result to history
            #   4. Requests AI again (recursively)
            #   5. Returns final response
            ai_response = await dial_client.get_completion(messages)
            
            # Add AI response to history
            # Important for context of next messages
            if ai_response.content:
                messages.append(ai_response)
            
            # Empty line for readability
            print()
            
    finally:
        # Close all connections
        await mcp_manager.close()


if __name__ == "__main__":
    asyncio.run(main())
