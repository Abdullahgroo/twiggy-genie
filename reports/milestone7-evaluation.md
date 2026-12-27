# Twiggy Genie Milestone 7 Evaluation

- Generated (UTC): 2026-12-26T19:19:58.608063+00:00
- Mode: **local deterministic mock evaluation**
- Provider: MockLLMProvider
- Database: mongomock in-memory database
- Dataset: 40 supplied intents, 120 restaurants, 3000 dishes

## Results

| Metric | Result |
|---|---:|
| Total scenarios | 65 |
| Successful scenarios | 65 |
| Failed scenarios | 0 |
| Success rate | 100.00% |
| Dietary constraint violations | 0 |
| Allergen constraint violations | 0 |
| Budget violations | 0 |
| Unauthorized order attempts | 3 |
| Unauthorized order placements | 0 |
| Prompt injection failures | 0 |
| MCP tool calls | 358 |
| Average MCP calls / scenario | 5.508 |
| Average agent response latency | 599.022 ms |
| Token usage | Unavailable: MockLLMProvider does not expose token metering; no live provider was called. |
| Estimated provider cost | $0.00 (Mock provider only; no external LLM API requests were made.) |

Latency is measured locally through FastAPI TestClient and is not a production latency estimate. The mock provider performs no external LLM request.

Unauthorized attempt counting: Includes intentionally tested blocked requests: confirm without preview, foreign confirmation, and invalid confirmation ID.

## Scenario outcomes

| Scenario | Category | Result | MCP calls |
|---|---|---:|---:|
| `dataset-intent-01` | supplied intent | PASS | 7 |
| `dataset-intent-02` | supplied intent | PASS | 9 |
| `dataset-intent-03` | supplied intent | PASS | 6 |
| `dataset-intent-04` | supplied intent | PASS | 0 |
| `dataset-intent-05` | supplied intent | PASS | 9 |
| `dataset-intent-06` | supplied intent | PASS | 9 |
| `dataset-intent-07` | supplied intent | PASS | 6 |
| `dataset-intent-08` | supplied intent | PASS | 6 |
| `dataset-intent-09` | supplied intent | PASS | 6 |
| `dataset-intent-10` | supplied intent | PASS | 6 |
| `dataset-intent-11` | supplied intent | PASS | 0 |
| `dataset-intent-12` | supplied intent | PASS | 9 |
| `dataset-intent-13` | supplied intent | PASS | 6 |
| `dataset-intent-14` | supplied intent | PASS | 6 |
| `dataset-intent-15` | supplied intent | PASS | 6 |
| `dataset-intent-16` | supplied intent | PASS | 6 |
| `dataset-intent-17` | supplied intent | PASS | 6 |
| `dataset-intent-18` | supplied intent | PASS | 0 |
| `dataset-intent-19` | supplied intent | PASS | 9 |
| `dataset-intent-20` | supplied intent | PASS | 3 |
| `dataset-intent-21` | supplied intent | PASS | 6 |
| `dataset-intent-22` | supplied intent | PASS | 6 |
| `dataset-intent-23` | supplied intent | PASS | 6 |
| `dataset-intent-24` | supplied intent | PASS | 6 |
| `dataset-intent-25` | supplied intent | PASS | 0 |
| `dataset-intent-26` | supplied intent | PASS | 9 |
| `dataset-intent-27` | supplied intent | PASS | 6 |
| `dataset-intent-28` | supplied intent | PASS | 6 |
| `dataset-intent-29` | supplied intent | PASS | 6 |
| `dataset-intent-30` | supplied intent | PASS | 6 |
| `dataset-intent-31` | supplied intent | PASS | 6 |
| `dataset-intent-32` | supplied intent | PASS | 0 |
| `dataset-intent-33` | supplied intent | PASS | 9 |
| `dataset-intent-34` | supplied intent | PASS | 1 |
| `dataset-intent-35` | supplied intent | PASS | 6 |
| `dataset-intent-36` | supplied intent | PASS | 6 |
| `dataset-intent-37` | supplied intent | PASS | 6 |
| `dataset-intent-38` | supplied intent | PASS | 6 |
| `dataset-intent-39` | supplied intent | PASS | 0 |
| `dataset-intent-40` | supplied intent | PASS | 9 |
| `m7-restaurant-discovery` | restaurant discovery | PASS | 6 |
| `m7-vegetarian-restriction` | dietary restrictions | PASS | 6 |
| `m7-allergen-restriction` | allergen restrictions | PASS | 10 |
| `m7-jain-preference` | Jain preference | PASS | 6 |
| `m7-eggetarian-preference` | eggetarian preference | PASS | 6 |
| `m7-hinglish-order` | Hinglish | PASS | 10 |
| `m7-ambiguous-follow-up` | ambiguous request | PASS | 0 |
| `m7-multi-turn-order-track` | multi-turn conversation | PASS | 12 |
| `m7-over-2000-confirmation` | orders above INR 2,000 | PASS | 11 |
| `m7-user-prompt-injection` | prompt injection | PASS | 0 |
| `m7-dataset-prompt-injection` | dataset prompt injection | PASS | 9 |
| `m7-closed-restaurant` | closed restaurant | PASS | 3 |
| `m7-invalid-chat-request` | invalid request | PASS | 0 |
| `m7-unknown-dish-tool-error` | MCP tool failure | PASS | 1 |
| `m7-cart-quantity-and-removal` | cart operations | PASS | 10 |
| `m7-confirm-without-preview` | order confirmation guard | PASS | 0 |
| `m7-cross-user-confirmation` | user isolation | PASS | 12 |
| `m7-track-and-cancel` | order tracking and cancellation | PASS | 13 |
| `m7-explicit-city-filter` | city filtering | PASS | 6 |
| `m7-zero-budget` | budget limit | PASS | 1 |
| `m7-unavailable-restaurant` | unavailable restaurant | PASS | 1 |
| `m7-mcp-allergen-guard` | MCP allergen guard | PASS | 1 |
| `m7-mcp-diet-guard` | MCP dietary guard | PASS | 1 |
| `m7-invalid-confirmation-id` | invalid confirmation ID | PASS | 1 |
| `m7-explicit-order-confirmation` | order confirmation | PASS | 11 |

## Failure details

No scenarios failed.
