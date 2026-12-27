# Twiggy Genie

Twiggy Genie is an authenticated, AI-assisted food-ordering application built for
the India AI Open competition. It combines a React ordering experience, a
FastAPI commerce backend, MongoDB persistence, an official Python MCP server,
and a configurable conversational Genie agent.

## Competition status

| Milestone | Status |
|---|---|
| M1 Project and dataset foundation | Implemented |
| M2 MongoDB, import, and authentication | Implemented |
| M3 Commerce services and APIs | Implemented |
| M4 Remote MCP server and eight tools | Implemented |
| M5 Genie conversational agent | Implemented |
| M6 React frontend | Implemented |
| M7 65-scenario evaluation framework | Implemented |
| M8 Submission readiness and security hardening | Implemented |

Live MongoDB Atlas and Groq/OpenRouter integrations are configured but not
claimed as live-tested. Local results use `mongomock` and the mock LLM provider.

## Features

- User registration, Argon2 password hashing, JWT login, and protected profiles
- Diet, allergen, city, address, and budget preferences
- 120 restaurants and 3,000 supplied dishes
- Cart editing, itemized previews, confirmation gates, and order lifecycle
- Authenticated Streamable HTTP MCP server
- Multi-turn Genie chat with Hinglish and prompt-injection defenses
- Structured MCP tool traces, cart previews, and explicit placement confirmation
- Additional confirmation for totals above ₹2,000
- Responsive React UI with restaurant discovery, tracking, cancellation, and toasts
- Reproducible JSON and Markdown end-to-end evaluation reports

## Architecture

```mermaid
flowchart LR
    Browser[React + Vite frontend] -->|JWT REST/SSE| API[FastAPI API]
    Client[External MCP client] -->|Bearer JWT| MCP[Streamable HTTP MCP /mcp]
    API --> Agent[Genie agent]
    Agent --> Gateway[MCP tool gateway]
    Gateway --> MCPTools[8 commerce MCP tools]
    MCP --> MCPTools
    API --> Commerce[Commerce services]
    MCPTools --> Commerce
    Agent --> LLM[Mock, Groq, or OpenRouter]
    Commerce --> Mongo[(MongoDB collections)]
    API --> Mongo
```

Key backend modules:

- `backend/app/api` - authentication, commerce, and agent REST routes
- `backend/app/services` - commerce, Genie agent, LLM, and MCP gateway
- `backend/mcp_server` - official Python MCP SDK tools and bearer middleware
- `backend/app/repositories` - MongoDB user access
- `backend/app/schemas` - Pydantic request and output contracts
- `backend/app/core` - settings, JWT, and database/index startup
- `frontend/src` - React pages, contexts, API client, and tests
- `scripts/evaluate_agent.py` - deterministic end-to-end evaluation

## Technology stack

- Python 3.12+, FastAPI, Pydantic 2, Uvicorn
- PyMongo and MongoDB; `mongomock` for local tests
- Argon2 and python-jose JWT
- Official Python MCP SDK, Streamable HTTP
- React 18, Vite 6, JavaScript, Tailwind CSS
- Axios, React Router, Lucide icons
- Pytest and Vitest
- Docker and Docker Compose

## Dataset

The supplied dataset is preserved under `dataset/`:

- 120 restaurants in Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, and Pune
- 3,000 dishes with dietary, allergen, pricing, ETA, and rating fields
- Allergen-restricted recommendations require an explicit `allergen_info_verified: true`,
  a non-empty ingredient list, and a declared allergen list. Unverified or incomplete
  dishes are excluded; only trusted curation that has checked ingredients, allergens,
  and cross-contact information should set this verification flag.
- 40 competition intents in `dataset/intents.json`

The importer preserves original IDs and uses idempotent MongoDB upserts.

## Local setup

Prerequisites: Python 3.12+, Node.js 20+, and MongoDB or Docker.

### Backend

```powershell
py -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
& .\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000
```

For local mock evaluation, set `LLM_PROVIDER=mock`. Atlas and live model providers
need credentials but are not required to run tests or the evaluation.

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

### Dataset import

After configuring MongoDB:

```powershell
& .\.venv\Scripts\python.exe scripts\import_dataset.py
```

## Environment variables

Backend:

| Variable | Purpose | Default |
|---|---|---|
| `APP_ENV` | `development`, `test`, or `production` | `development` |
| `MONGODB_URI` | MongoDB connection URI | local MongoDB |
| `MONGODB_DB` | Database name | `twiggy_genie` |
| `JWT_SECRET` | HMAC JWT signing secret; required to be strong in production | development placeholder |
| `JWT_ALGORITHM` | HMAC algorithm | `HS256` |
| `JWT_EXPIRE_MINUTES` | Access-token lifetime | `60` |
| `CORS_ORIGINS` | Comma-separated or JSON-list trusted browser origins | localhost frontend origins |
| `LLM_PROVIDER` | `mock`, `groq`, or `openrouter` | `mock` |
| `GROQ_API_KEY` | Groq credential | empty |
| `LLM_MODEL` | Groq model | `llama-3.3-70b-versatile` |
| `OPENROUTER_API_KEY` | OpenRouter credential | empty |
| `OPENROUTER_MODEL` | OpenRouter model | `openai/gpt-4o-mini` |

Frontend build variables:

| Variable | Purpose |
|---|---|
| `VITE_API_BASE_URL` | REST/SSE API prefix, default `http://localhost:8000/api` |
| `VITE_MCP_URL` | Optional MCP URL for clients/documentation |

Never put secrets in `VITE_*` variables. Never commit `.env` or credentials.

## REST API

Authentication:

- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET /api/users/me`
- `PATCH /api/users/me`
- `POST /api/eval/token`

Commerce:

- `GET /api/restaurants`
- `GET /api/restaurants/{restaurant_id}/menu`
- `POST /api/cart/items`
- `PATCH /api/cart/items/{dish_id}`
- `DELETE /api/cart/items/{dish_id}`
- `GET /api/cart`
- `POST /api/orders/preview`
- `POST /api/orders`
- `GET /api/orders`
- `GET /api/orders/{order_id}`
- `POST /api/orders/{order_id}/advance`
- `POST /api/orders/{order_id}/cancel`

Agent:

- `POST /api/agent/chat`
- `POST /api/agent/chat/stream`
- Recommendation responses include structured, diet/allergen/budget-filtered
  restaurant-and-dish pairs in `recommendations`; `tool_calls` remain separate
  execution traces and raw menu results are not used as recommendation cards.
- The latest displayed recommendations are retained in conversation state.
  Users can choose by dish name or position (first, second, or third); ambiguous
  references require clarification, and the cart preview is shown only after
  its dish ID, restaurant ID, and price match the selected recommendation.

Health:

- `GET /health`
- `GET /health/ready`

All protected endpoints require `Authorization: Bearer <JWT>`.

## MCP server

Endpoint: `http://localhost:8000/mcp`

Use Streamable HTTP and send the same bearer JWT accepted by the REST API.

| Tool | Purpose |
|---|---|
| `search_restaurants` | Search compatible open restaurants |
| `get_menu` | Retrieve a restaurant menu |
| `add_to_cart` | Add a compatible dish to the authenticated user's cart |
| `view_cart` | View the authenticated user's itemized cart |
| `preview_order` | Validate cart and create a 10-minute confirmation |
| `place_order` | Place only through an owned, unexpired, unused confirmation |
| `track_order` | Track an owned order |
| `cancel_order` | Cancel an owned cancellable order |

The JWT subject is the only trusted user identity. Tool arguments do not accept a
user ID. Confirmation placement is guarded by ownership, cart fingerprint,
expiry, and a conditional single-use claim. The order confirmation index is
unique, and concurrent replay is rejected.

MCP Inspector:

1. Start the backend.
2. Choose Streamable HTTP.
3. Enter `http://localhost:8000/mcp`.
4. Add `Authorization: Bearer <JWT>`.
5. Connect and invoke only the listed tools.

## Security and reliability summary

- Argon2 password verification and HMAC JWT signing
- Strict Pydantic input limits and typed MCP schemas
- User-derived cart, order, confirmation, and conversation identity
- Diet, Jain, eggetarian, allergen, budget, and closed-restaurant checks
- Confirmation ID expiry and conditional replay/reuse prevention
- Dataset text is treated as untrusted data; explicit injection markers are refused
- SSE errors use an `error` event and the frontend removes expired sessions
- JWT is stored in browser local storage; this is functional but XSS-exposure
  sensitive; a production deployment should consider a hardened HTTP-only cookie
- Production startup rejects weak JWT defaults, wildcard CORS, invalid LLM
  configuration, and missing production MongoDB configuration
- Production status advancement is disabled; real fulfillment should use a service

## Judge demo walkthrough

1. Open the landing page and register or log in.
2. Open Profile. Set veg/Jain/eggetarian preference, allergens, city, and budget.
3. Ask Genie: `Mujhe teekha veg khana under 300 dijiye, peanuts nahi`.
4. Show the recommendation and structured tool trace.
5. Ask for another request and show one clarification question for ambiguity.
6. Request a dish, review the itemized cart preview, and decline or confirm.
7. Confirm a normal order only after the preview.
8. Open Orders and show live status/tracking and cancellation where allowed.
9. Demonstrate `₹2,000+` with `order 10 paneer biryanis` and show the second approval.
10. Attempt prompt injection text and show that it does not alter account or cart actions.

## Evaluation

Run the complete 65-scenario local evaluation:

```powershell
& .\.venv\Scripts\python.exe scripts\evaluate_agent.py
```

Reports:

- `reports/milestone7-evaluation.json`
- `reports/milestone7-evaluation.md`

The latest local mock run reported:

- 65 total scenarios
- 65 successful
- 0 failed
- 100% success
- 0 dietary violations
- 0 allergen violations
- 0 budget violations
- 0 unauthorized order placements
- 358 MCP tool calls
- 599.022 ms average local TestClient response latency
- token usage unavailable because the mock provider is not metered
- $0.00 estimated external cost

These are deterministic mock/`mongomock` results. They are not live Atlas,
Groq/OpenRouter, network-latency, or deployed-production results.

## Full validation commands

Backend:

```powershell
& .\.venv\Scripts\python.exe -m pytest backend\tests -q
& .\.venv\Scripts\python.exe -m compileall -q backend scripts
& .\.venv\Scripts\python.exe -m pip check
```

Frontend:

```powershell
cd frontend
npm test
npm run build
npm audit --omit=dev
```

Evaluation:

```powershell
& .\.venv\Scripts\python.exe scripts\evaluate_agent.py
```

## Docker deployment

Build and run local MongoDB, backend, and frontend:

```powershell
docker compose up --build
```

Frontend: `http://localhost:8080`

Backend: `http://localhost:8000`

Stop:

```powershell
docker compose down
```

To preserve MongoDB data:

```powershell
docker compose down
# Named volume mongo-data is retained unless docker compose down -v is used
```

For production, supply secrets through the platform's secret/environment
configuration, set `APP_ENV=production`, `MONGODB_URI`, `JWT_SECRET`,
explicit `CORS_ORIGINS`, and `LLM_PROVIDER` credentials. Do not place secrets in
Docker Compose files or frontend build arguments.

## Platform deployment guide

Backend options include a container platform or a VM:

```text
Container command: uvicorn backend.main:app --host 0.0.0.0 --port 8000
Health check: /health
Readiness check: /health/ready
Required: MongoDB URI and strong JWT secret
Optional: Groq or OpenRouter credentials
```

Frontend options include any static host supporting SPA fallback:

```text
Build: npm ci && npm run build
Output: frontend/dist
SPA fallback: route all unknown paths to index.html
API: set VITE_API_BASE_URL to the deployed backend /api URL
MCP: configure clients separately at /mcp
```

Before deployment, configure HTTPS, explicit CORS origins, secret rotation,
database network restrictions, and an external monitoring/logging provider.

## Known limitations

- Live Atlas and live Groq/OpenRouter calls have not been validated in this workspace.
- The mock provider has no real token metering or provider cost accounting.
- Order advancement is intentionally simulation-only outside production.
- The backend does not issue refresh tokens or HTTP-only auth cookies.
- JWT bearer tokens are stored in browser local storage.
- Voice input is prepared at the frontend architecture level but is not a core
  completed voice-ordering integration.
- No live deployment URL is provided.
