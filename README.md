# Verified Delivery Harness — Larkspur Pantry

A Relay-based delivery harness that implements Sim Hours **Factory contract v1** (`factory@1.0.0`) and was run on the **Larkspur Pantry** graded scenario for TRP2 Week 2 (The Verified Delivery Harness).

## What this is

- **Contract implemented:** Factory contract v1 (`describe`, `submit_order`, `order_status`, `deliver`) over Relay transport.
- **Graded scenario run:** `Larkspur Pantry` — run id `01a28ce7-f313-722e-a3e2-21ac343beda5`.
- **Additional scenarios used for testing:** `factory-contract-check` and `halden-trail`.

## Overview

The harness connects outbound to Sim Hours via the Relay MCP transport (no public HTTPS address required). It exposes the Factory contract front door tools:

- `describe`
- `submit_order`
- `order_status`
- `deliver`

On `submit_order`, the harness starts a background discovery thread that calls the world MCP door (`view`, `ask_person`, `mark_build_complete`). Live deliveries are handled by `deliver` with idempotency on `request_id`, and duplicate Relay messages are deduplicated by `message_id`. `submit_order` deduplicates on `order_id:run_id` so a new run with the same order id is not skipped.

## Architecture

- `src/relay_client.py` — Long-polls Sim Hours Relay (`endpoint_inbox_next` → `endpoint_inbox_ack` → handle → `endpoint_reply`), parses MCP tool results, handles SSE, and retries transient failures.
- `src/handlers.py` — Implements Factory contract tool handlers (`describe`, `submit_order`, `deliver`, `order_status`) and starts discovery for new products.
- `src/discovery.py` — Background discovery: calls `view()`, `ask_person()`, logs conversations to `conversations/`, and calls `mark_build_complete()` with a release record.
- `src/world_client.py` — MCP client for the world door using `factory_token` / `app_token`; performs MCP `initialize` and unwraps `structuredContent` / `content[].text`.
- `src/idempotency.py` — File-backed thread-safe dedup store for order keys, `request_id`, and `message_id`.
- `src/rule_engine.py` — Halden Trail R1–R12 reference decision logic used only for local unit tests.
- `tests/` — Local pytest suite (`test_handlers.py`, `test_rule_engine.py`).

## Configuration

Set the Relay connection through environment variables. **Do not commit secrets.**

```bash
export RELAY_URL="https://<simhours-host>/api/mcp/relay"
export RELAY_KEY="<your relay key>"