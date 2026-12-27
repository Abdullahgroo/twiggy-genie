# Twiggy Genie Final Submission Report

## Implemented feature checklist

- [x] Dataset-backed restaurant and dish discovery
- [x] Argon2 registration, login, and JWT authentication
- [x] Profile diet, allergens, address, city, and budget memory
- [x] Cart operations and itemized previews
- [x] Confirmation-gated order placement
- [x] Additional confirmation above ₹2,000
- [x] Eight authenticated Streamable HTTP MCP tools
- [x] Genie multi-turn chat and mock/real LLM configuration
- [x] Hinglish parsing and prompt-injection refusal
- [x] Responsive React frontend
- [x] Order history, tracking, and cancellation
- [x] Structured MCP tool visualization
- [x] 65-scenario reproducible evaluation
- [x] Docker and Docker Compose deployment assets

## Exact local setup

```powershell
py -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
& .\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000
```

Second terminal:

```powershell
cd frontend
npm install
npm run dev
```

## Deployment commands

```powershell
docker compose up --build
```

Backend container:

```text
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Frontend build:

```powershell
cd frontend
npm ci
npm run build
```

## Evaluation metrics

- Total scenarios: 65
- Successful: 65
- Failed: 0
- Success rate: 100%
- Dietary violations: 0
- Allergen violations: 0
- Budget violations: 0
- Unauthorized order placements: 0
- Prompt-injection failures: 0
- MCP tool calls: 358
- Average MCP calls/scenario: 5.508
- Average local agent latency: 599.022 ms
- Token usage: unavailable in mock provider
- Estimated mock cost: $0.00

## Final validation status

- Backend M1-M8 tests: 36 passed
- Frontend Vitest tests: 9 passed
- Frontend production build: passed with Vite 8
- Python compile check: passed
- `pip check`: passed
- `pip-audit`: 0 known vulnerabilities after removal of orphaned `python-jose/ecdsa`
- npm full audit: 0 vulnerabilities
- Docker CLI: unavailable in the validation environment; Docker assets were created
  but a live container build and Compose startup were not executed

## Judge demonstration script

1. Register and set profile constraints.
2. Request a Hinglish vegetarian dish under budget.
3. Show structured MCP tool traces.
4. Ask an ambiguous request and show one clarification.
5. Review cart preview and explicitly confirm.
6. Show a total above ₹2,000 requiring second approval.
7. Track and cancel an allowed order.
8. Attempt prompt injection and show no account/cart action changes.
9. Show order isolation and cross-user rejection.

## Recommended screenshots

- Landing page
- Profile with diet/allergens/budget
- Genie recommendation and tool traces
- Cart preview
- High-value confirmation
- Order tracking
- MCP Inspector tool list
- Evaluation report summary

## Known limitations

- Atlas and live Groq/OpenRouter integrations are not live-tested.
- Mock evaluation does not measure real provider latency or token usage.
- Browser JWT local storage is sensitive to XSS and may be replaced with
  HTTP-only cookies for a hardened production deployment.
- Production status advancement requires a real fulfillment integration.
- Voice ordering is not a completed production feature.
- No production deployment URL is fabricated.

## Live integration checklist

1. Create Atlas cluster and database user.
2. Set `MONGODB_URI` and `MONGODB_DB`.
3. Generate at least 32 bytes of high-entropy JWT secret.
4. Set explicit production CORS origins.
5. Configure Groq or OpenRouter and model.
6. Run dataset import.
7. Deploy backend over HTTPS.
8. Deploy frontend over HTTPS with `/api` routed to backend.
9. Test bearer-authenticated MCP connection.
10. Execute a live end-to-end order with sandbox/test data.
