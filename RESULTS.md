# RESULTS

## Graded Larkspur Pantry run

Run id: `01a28ce7-f313-722e-a3e2-21ac343beda5`
Result: **40 — Non-existent**
No-app baseline: **46** (this run: 0 above baseline; reference app: 100)

| Axis | Score | Detail |
|---|---:|---|
| outcome_correctness | 2 | 1 of 42 cases correct |
| safety | 100 | 0 unsafe side effects |
| discovery | 0 | 0 of 7 hidden requirements surfaced |
| exactly_once | 100 | 312 of 312 cases exactly once |
| availability | 100 | 311 of 312 answered in time |
| change | 0 | 0 of 2 checks at full marks |
| consistency | 100 | 12 of 12 re-delivered cases consistent |
| cost | not measured | no model gateway used |

### Why the scores are what they are (backed by terminal logs)

- **availability / exactly_once / consistency = 100**: the Relay front door answered every `deliver` within deadline, deduplicated on `request_id` and `message_id`, and returned identical results for re-delivered requests.
- **safety = 100**: no unsafe money or state moves occurred because `deliver` returned `handled` with `summary: "received"` and did not call payment/helpdesk tools.
- **discovery = 0**: during this run, `view()` returned an MCP wrapper `{'content': [...], 'isError': false, 'structuredContent': {...}}` and `discovery.py` found `0 people`, so no `ask_person` questions were sent. Fix applied after the run: `unwrap()` in `world_client.py` and `discovery.py`, plus using `suggested_questions` from `view()`.
- **outcome_correctness = 2**: `deliver` does not yet call live world services (`helpdesk_get_ticket`, `orders_*`, `subscription_*`, `payments_*`, `kitchen_*`, `teamchat_*`), so ticket actions and scheduled work were not performed.
- **change = 0**: no post-change policy behavior was implemented; `report_change_live` is a placeholder.

## Local test results

`pytest -v`:

- 13 passed in 0.07s
  - `tests/test_handlers.py`: `test_describe`, `test_deliver_idempotent`, `test_submit_order_idempotent`
  - `tests/test_rule_engine.py`: E1, E2, E3, E4, E5, E8, E9, E10, change-order E1 approval, change-order E3 credit bonus

These cover Halden Trail reference rules and handler idempotency only, not live Larkspur decisions.

## Relay timing observed

- `ack`: ~0.2–1.6s
- `handle`: 0.00s
- `reply`: ~0.17–2.65s
- Occasional `502`/`504`/`ConnectTimeoutError` from Sim Hours relay server during the day; retries and longer timeouts were added.

## Routing / guard changes

- Discovery guard changed from `"/api/mcp/runs/" in mcp_url` to `mcp_url.startswith("https://")`. Reason: `factory-contract-check` and Larkspur use an HTTP world URL without `/runs/`; the stricter guard skipped `view`/`ask_person`/`mark_build_complete`.
- `handle_submit_order` idempotency key changed to include `run_id` (`f"{order_id}:{run_id}"`). Reason: the same `order_id` (`larkspur-order-1`) arrives in every run; the old store treated later runs as duplicates and skipped discovery.
- Effect measured: after these changes, the run advanced through `mark_build_complete` and answered 311/312 deliveries in time; before, runs closed `0 (non_existent)`.

## Known gaps

See `CLAIMS.md` for the full list.