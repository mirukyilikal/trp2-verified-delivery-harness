# DESIGN

**Scenario under test:** Larkspur Pantry (graded run). **Factory contract v1** (`factory@1.0.0`) is the protocol the harness implements, not the scenario name. `factory-contract-check` and `halden-trail` were used only for contract/smoke testing.

## Front door

The harness registers in Sim Hours as a Factory contract v1 endpoint using the **Relay** transport. It connects outbound to the Sim Hours relay MCP server with `RELAY_URL` and `RELAY_KEY` environment variables and long-polls:

`endpoint_inbox_next` → `endpoint_inbox_ack` → handle (`health`, `call`, `webhook`, `probe`) → `endpoint_reply`.

`src/relay_client.py` implements the loop, parses MCP `tools/call` results (`structuredContent` or `content[].text`), handles SSE responses, and retries transient failures. The four front door tools are:

- `describe` — returns `contract_version: "1"`, harness name and version.
- `submit_order` — deduplicates on `order_id:run_id`, accepts immediately, and starts background discovery for `new_product` or calls `report_change_live` for `change`.
- `order_status` — returns current state (`live`).
- `deliver` — deduplicates on `request_id` and returns the stored first result.

The `order_id:run_id` dedup key is used because the same `order_id` (e.g. `larkspur-order-1`) arrives in every run; using only `order_id` caused later runs to be treated as duplicates and skip discovery.

## Discovery and the mold

On `submit_order` for a new product, `src/handlers.py` starts a daemon thread running `src/discovery.py`. When `world.mcp_url` is an `https://` URL, discovery calls `view()` to read the brief and people, then `ask_person()` for each person using `suggested_questions` from `view()` when present. Q&A is appended to `conversations/<order_id>.jsonl`.

`src/world_client.py` performs an MCP `initialize` handshake before `tools/call` and unwraps `structuredContent` / `content[].text`, because `view()` returns an MCP wrapper rather than raw JSON.

**Current gap:** replies are logged but not yet parsed into structured rules/mold, and defaults are not yet explicitly marked. In the scored Larkspur run, `view()` returned a wrapper and discovery found 0 people; the unwrap logic was added after that run.

## Stages and routing

The repository contains a local rule engine (`src/rule_engine.py`) for Halden Trail R1–R12 and change-order thresholds used only for local unit tests. A full agentic stage/routing pipeline (analyse → plan → implement → evaluate) and ledger population are **not yet wired into the live run path**.

## Checks and gate

No separate holdout checks repository is implemented yet. The intent is for checks to live outside the building agents' reach, written by an independent examiner from the client's rules, with money-moving rules tested more than once and mutation testing used to find weak checks. **Current gap:** this layer is not implemented.

## Deployment and traffic channel

The harness receives live `deliver` calls through the Relay front door and answers them within deadline with idempotency on `request_id`. In the scored Larkspur run, availability was 100 (311/312 answered in time), exactly_once 100 (312/312), and consistency 100 (12/12).

`src/handlers.py` currently returns `status: "handled"` with `summary: "received"` and does **not** yet call live world services (`helpdesk_get_ticket`, `orders_*`, `subscription_*`, `payments_*`, `kitchen_*`, `teamchat_*`). That is why outcome_correctness was 2 (1/42) and safety 100 (0 unsafe side effects because no world side effects were made). Version attribution (`served_by_version`) and blue-green switching are not yet implemented.

## Change while live

On `submit_order` with `kind: "change"`, the harness calls `report_change_live(order_id, "1.0.1")` as a placeholder. It does not yet rebuild, gate, or switch traffic to a new version, and post-change deliveries do not yet follow an updated policy. The change axis scored 0 of 2 checks.

## Evidence

- `conversations/` — Q&A logs from discovery (when `ask_person` runs).
- `deliveries/` — delivery records per run.
- `ledger/` — stage/run ledger entries.

Known gaps and backing files are listed in `CLAIMS.md`, and the scored run details are in `RESULTS.md`.