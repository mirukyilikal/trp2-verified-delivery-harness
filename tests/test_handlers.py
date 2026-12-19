from src import handlers
from src.idempotency import IdempotencyStore

def test_describe():
    d = handlers.handle_describe()
    assert d["contract_version"] == "1"

def test_deliver_idempotent():
    handlers.store = IdempotencyStore(path="/tmp/test_idem.json")
    a = handlers.handle_deliver({"request_id": "r1"})
    b = handlers.handle_deliver({"request_id": "r1"})
    assert a == b
    assert a["status"] == "handled"

def test_submit_order_idempotent():
    handlers.store = IdempotencyStore(path="/tmp/test_idem2.json")
    payload = {
        "order_id": "o1",
        "world": {"factory_token": "f", "app_token": "a"},
    }
    a = handlers.handle_submit_order(payload)
    b = handlers.handle_submit_order(payload)
    assert a["accepted"] and b["accepted"]