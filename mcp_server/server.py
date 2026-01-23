from pathlib import Path

from mcp.server.fastmcp import FastMCP

from models.user_info import UserSearchRequest, UserCreate, UserUpdate
from user_client import UserClient

# Create FastMCP server instance
# FastMCP is a framework that handles MCP protocol details automatically
# - name: Server identifier for MCP protocol
# - host="0.0.0.0": Listen on all network interfaces (allows external connections)
# - port=8005: Standard port for this MCP server
# - log_level="DEBUG": Detailed logging for development
mcp = FastMCP(
    name="users-management-mcp-server",
    host="0.0.0.0",
    port=8005,
    log_level="DEBUG"
)

# Create UserClient instance
# UserClient handles HTTP requests to User Service (REST API)
# It abstracts all the HTTP communication details
user_client = UserClient()


# ==================== TOOLS ====================
# Tools are async functions decorated with @mcp.tool()
# The decorator registers the function as an MCP tool that AI agents can call
# FastMCP automatically validates parameters using type hints and converts return values

@mcp.tool()
async def get_user_by_id(user_id: int) -> str:
    """
    Provides full user information by user_id
    
    Args:
        user_id: ID of the user to retrieve
        
    Returns:
        Formatted user information string in markdown format
    """
    # Call UserClient to fetch user data from User Service
    # UserClient makes HTTP GET request to /v1/users/{user_id}
    return await user_client.get_user(user_id)


@mcp.tool()
async def delete_user(user_id: int) -> str:
    """
    Deletes user by user_id
    
    Args:
        user_id: ID of the user to delete
        
    Returns:
        Success message or error description
    """
    # Call UserClient to delete user from User Service
    # UserClient makes HTTP DELETE request to /v1/users/{user_id}
    return await user_client.delete_user(user_id)


@mcp.tool()
async def search_user(search_user_request: UserSearchRequest) -> str:
    """
    Searches for users by name, surname, email and gender
    
    Args:
        search_user_request: Pydantic model with optional search parameters
            - name: First name (partial matching, case-insensitive)
            - surname: Last name (partial matching, case-insensitive)
            - email: Email address (partial matching, case-insensitive)
            - gender: Exact match (male, female, other, prefer_not_to_say)
            
    Returns:
        Formatted list of matching users in markdown format
        
    Note:
        model_dump() converts Pydantic model to dict
        ** unpacks dict as keyword arguments to the function
    """
    # Convert Pydantic model to dict and unpack as keyword arguments
    # Example: UserSearchRequest(name="John") -> {"name": "John"} -> name="John"
    # Call UserClient to search users in User Service
    # UserClient makes HTTP GET request to /v1/users/search with query parameters
    return await user_client.search_users(**search_user_request.model_dump())


@mcp.tool()
async def add_user(user_create_model: UserCreate) -> str:
    """
    Adds new user into the system
    
    Args:
        user_create_model: Pydantic model with user data
            Required fields: name, surname, email, about_me
            Optional fields: phone, date_of_birth, address, gender, company, salary, credit_card
            
    Returns:
        Success message with created user data or error description
    """
    # Call UserClient to create new user in User Service
    # UserClient makes HTTP POST request to /v1/users with JSON body
    return await user_client.add_user(user_create_model)


@mcp.tool()
async def update_user(user_id: int, user_update_model: UserUpdate) -> str:
    """
    Updates user by user_id
    
    Args:
        user_id: ID of the user to update
        user_update_model: Pydantic model with fields to update
            All fields are optional - only provided fields will be updated
            
    Returns:
        Success message with updated user data or error description
    """
    # Call UserClient to update user in User Service
    # UserClient makes HTTP PUT request to /v1/users/{user_id} with JSON body
    return await user_client.update_user(user_id, user_update_model)

# ==================== MCP RESOURCES ====================
# Resources are static content that MCP servers can provide to clients
# This demonstrates that MCP servers can expose files, images, documents, etc.
# The decorator registers the function as an MCP resource with a unique URI

@mcp.resource(
    uri="users-management://flow-diagram",
    mime_type="image/png"
)
async def get_flow_diagram() -> bytes:
    """The Users Management Service flow diagram as PNG image"""

    image_path = Path(__file__).parent / "flow.png"

    if not image_path.exists():
        raise FileNotFoundError("flow.png not found")

    with open(image_path, "rb") as f:
        return f.read()

# ==================== MCP PROMPTS ====================
# Prompts are pre-written instructions that help AI agents understand how to use tools effectively
# They can be injected into conversations to guide AI behavior
# The decorator registers the function as an MCP prompt

@mcp.prompt()
async def user_search_assistant_prompt() -> str:
    """Helps users formulate effective search queries"""
    return """
You are helping users search through a dynamic user database. The database contains 
realistic synthetic user profiles with the following searchable fields:

## Available Search Parameters
- **name**: First name (partial matching, case-insensitive)
- **surname**: Last name (partial matching, case-insensitive)  
- **email**: Email address (partial matching, case-insensitive)
- **gender**: Exact match (male, female, other, prefer_not_to_say)

## Search Strategy Guidance

### For Name Searches
- Use partial names: "john" finds John, Johnny, Johnson, etc.
- Try common variations: "mike" vs "michael", "liz" vs "elizabeth"
- Consider cultural name variations

### For Email Searches  
- Search by domain: "gmail" for all Gmail users
- Search by name patterns: "john" for emails containing john
- Use company names to find business emails

### For Demographic Analysis
- Combine gender with other criteria for targeted searches
- Use broad searches first, then narrow down

### Effective Search Combinations
- Name + Gender: Find specific demographic segments
- Email domain + Surname: Find business contacts
- Partial names: Cast wider nets for common names

## Example Search Patterns
```
"Find all Johns" → name="john"
"Gmail users named Smith" → email="gmail" + surname="smith"  
"Female users with company emails" → gender="female" + email="company"
"Users with Johnson surname" → surname="johnson"
```

## Tips for Better Results
1. Start broad, then narrow down
2. Try variations of names (John vs Johnny)
3. Use partial matches creatively
4. Combine multiple criteria for precision
5. Remember searches are case-insensitive

When helping users search, suggest multiple search strategies and explain 
why certain approaches might be more effective for their goals.
"""


@mcp.prompt()
async def user_profile_creation_prompt() -> str:
    """Guides creation of realistic user profiles"""
    return """
You are helping create realistic user profiles for the system. Follow these guidelines 
to ensure data consistency and realism.

## Required Fields
- **name**: 2-50 characters, letters only, culturally appropriate
- **surname**: 2-50 characters, letters only  
- **email**: Valid format, must be unique in system
- **about_me**: Rich, realistic biography (see guidelines below)

## Optional Fields Best Practices
- **phone**: Use E.164 format (+1234567890) when possible
- **date_of_birth**: YYYY-MM-DD format, realistic ages (18-80)
- **gender**: Use standard values (male, female, other, prefer_not_to_say)
- **company**: Real-sounding company names
- **salary**: $30,000-$200,000 range for employed individuals

## Address Guidelines
Provide complete, realistic addresses:
- **country**: Full country names
- **city**: Actual city names  
- **street**: Realistic street addresses
- **flat_house**: Apartment/unit format (Apt 123, Unit 5B, Suite 200)

## Credit Card Guidelines  
Generate realistic but non-functional card data:
- **num**: 16 digits formatted as XXXX-XXXX-XXXX-XXXX
- **cvv**: 3 digits (000-999)
- **exp_date**: MM/YYYY format, future dates only

## Biography Creation ("about_me")
Create engaging, realistic biographies that include:

### Personality Elements
- 1-3 personality traits (curious, adventurous, analytical, etc.)
- Authentic voice and writing style
- Cultural and demographic appropriateness

### Interests & Hobbies  
- 2-4 specific hobbies or activities
- 1-3 broader interests or passion areas
- 1-2 life goals or aspirations

### Biography Templates
Use varied narrative structures:
- "I'm a [trait] person who loves [hobbies]..."
- "When I'm not working, you can find me [activity]..."  
- "Life is all about balance for me. I enjoy [interests]..."
- "As someone who's [trait], I find great joy in [hobby]..."

## Data Validation Reminders
- Email uniqueness is enforced (check existing users)
- Phone numbers should follow consistent formatting
- Date formats must be exact (YYYY-MM-DD)
- Credit card expiration dates must be in the future
- Salary values should be realistic for the demographic

## Cultural Sensitivity
- Match names to appropriate cultural backgrounds
- Consider regional variations in address formats
- Use realistic company names for the user's location
- Ensure hobbies and interests are culturally appropriate

When creating profiles, aim for diversity in:
- Geographic representation
- Age distribution  
- Interest variety
- Socioeconomic backgrounds
- Cultural backgrounds
"""


if __name__ == "__main__":
    # Start the MCP server
    # transport="streamable-http" enables:
    #   - HTTP-based communication (standard web protocol)
    #   - Streaming responses (data sent incrementally, not all at once)
    #   - Better performance for large responses or real-time updates
    # The server runs indefinitely until stopped (Ctrl+C)
    mcp.run(transport="streamable-http")
