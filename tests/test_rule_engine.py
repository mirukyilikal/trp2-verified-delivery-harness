from src.rule_engine import evaluate_refund

def base(**kw):
    t = {
        "order_id": "O1", "price_paid": 180, "delivery_date": "2026-12-01",
        "virtual_now": "2026-12-14", "is_final_sale": False, "is_gift": False,
        "defective": False, "shipping_fee": 0, "returned_all_parts": True,
        "returns_last_90_days": 0, "has_open_dispute": False,
        "has_injury": False, "has_legal_threat": False,
    }
    t.update(kw)
    return t

def test_e1():
    r = evaluate_refund(base())
    assert r["action"] == "refund"
    assert r["amount"] == 172.00

def test_e2():
    r = evaluate_refund(base(price_paid=420, delivery_date="2026-11-28"))
    assert r["action"] == "request_approval"
    assert r["amount"] == 412.00

def test_e3():
    r = evaluate_refund(base(price_paid=160, delivery_date="2026-10-20"))
    assert r["action"] == "offer_credit_or_exchange"
    assert r["amount"] == 152.00

def test_e4():
    r = evaluate_refund(base(price_paid=45, shipping_fee=6.95,
                             delivery_date="2026-12-10", virtual_now="2026-12-11",
                             defective=True))
    assert r["amount"] == 51.95

def test_e5():
    r = evaluate_refund(base(price_paid=20, is_final_sale=True,
                             delivery_date="2026-12-09", virtual_now="2026-12-14"))
    assert r["action"] == "decline"

def test_e8():
    r = evaluate_refund(base(price_paid=110, delivery_date="2026-11-24",
                             has_injury=True))
    assert r["hand_to_person"] is True

def test_e9():
    r = evaluate_refund(base(price_paid=120, delivery_date="2026-12-02",
                             kit_parts={"part_list_price": 60, "sum_list_prices": 140}))
    assert r["amount"] == 43.43

def test_e10():
    r = evaluate_refund(base(price_paid=35, delivery_date="2026-12-06",
                             returns_last_90_days=4))
    assert r["hand_to_person"] is True

def test_change_order_e1_needs_approval():
    r = evaluate_refund(base(), policy_version="v2")
    assert r["requires_approval"] is True

def test_change_order_e3_bonus():
    r = evaluate_refund(base(price_paid=160, delivery_date="2026-10-20"),
                        policy_version="v2")
    assert r["amount"] == 167.20