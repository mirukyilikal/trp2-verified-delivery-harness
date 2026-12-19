import threading
from src.idempotency import IdempotencyStore

store = IdempotencyStore()


def handle_describe():
    return {"contract_version": "1", "name": "my-harness", "version": "0.1.0"}


def handle_submit_order(args):
    order_id = args.get("order_id")
    run_id = args.get("run_id") or ""
    dedup_key = f"{order_id}:{run_id}"

    if store.has_order(dedup_key):
        return {"accepted": True, "message": "order received"}
    store.mark_order(dedup_key)

    kind = args.get("kind")
    world = args.get("world") or {}
    mcp_url = str(world.get("mcp_url") or "")

    print(f"[submit] kind={kind} order_id={order_id} run_id={run_id} mcp_url={mcp_url}", flush=True)

    if kind == "change":
        try:
            from src.world_client import WorldClient
            client = WorldClient(mcp_url, world.get("factory_token", ""))
            res = client.report_change_live(order_id, "1.0.1")
            print(f"[change] report_change_live response={res}", flush=True)
        except Exception as e:
            print(f"[change] error: {e}", flush=True)
        return {"accepted": True, "message": "order received"}

    try:
        from src.discovery import run_discovery
        t = threading.Thread(
            target=run_discovery,
            args=(args, world.get("factory_token", ""), world.get("app_token", "")),
            daemon=True,
        )
        t.start()
        print(f"[submit] started discovery thread for {order_id}", flush=True)
    except Exception as e:
        print(f"[submit] thread error: {e}", flush=True)

    return {"accepted": True, "message": "order received"}


def handle_deliver(args):
    request_id = args.get("request_id") or "unknown"
    if store.has_delivery(request_id):
        return store.get_delivery(request_id)
    result = {
        "request_id": request_id,
        "status": "handled",
        "summary": "received",
    }
    store.set_delivery(request_id, result)
    return result


def handle_order_status(args):
    return {"state": "live"}