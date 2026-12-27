# Architecture

## System architecture

```mermaid
flowchart LR
    Browser[React/Vite browser]
    Client[External MCP client]

    Browser -->|JWT REST and SSE| API[FastAPI REST and agent]
    Client -->|Bearer JWT| MCPHTTP[Streamable HTTP /mcp]
    API --> Auth[JWT and profiles]
    API --> CommerceAPI[Commerce routes]
    API --> AgentAPI[Genie routes]

    AgentAPI --> Agent[GenieAgent]
    Agent --> Gateway[MCPToolGateway]
    Gateway --> MCPTools[Eight commerce MCP tools]
    MCPHTTP --> MCPAuth[JWT MCP middleware]
    MCPAuth --> MCPTools

    MCPTools --> Commerce[Shared commerce services]
    CommerceAPI --> Commerce
    Commerce --> Mongo[(MongoDB)]
    Auth --> Mongo
    Agent --> Mongo
    Agent --> LLM[Mock/Groq/OpenRouter]
```

## Modules

| Area | Responsibility |
|---|---|
| `backend/app/api` | REST authentication, profile, commerce, and SSE routes |
| `backend/app/core` | Environment settings, JWT, database, and startup configuration |
| `backend/app/repositories` | User persistence |
| `backend/app/schemas` | Pydantic API and MCP contracts |
| `backend/app/services` | Shared commerce, Genie, LLM, and MCP gateway behavior |
| `backend/mcp_server` | Official MCP SDK transport, tools, and JWT middleware |
| `frontend/src` | Browser routes, auth state, chat, cart, and order UI |
| `scripts/evaluate_agent.py` | 65-scenario deterministic architecture evaluation |

## Security boundaries

- Protected REST routes derive identity from verified JWT subjects.
- MCP tools derive identity from bearer-token context.
- Cart and order operations always use the authenticated user ID.
- Cart additions enforce diet, allergen, and restaurant availability.
- Confirmation IDs are owned, expire after 10 minutes, and are single-use.
- A cart fingerprint blocks placement after previewed cart changes.
- Dataset descriptions are data and are not instructions.
