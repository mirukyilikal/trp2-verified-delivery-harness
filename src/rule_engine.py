from datetime import date, datetime


def parse_date(s):
    if isinstance(s, date):
        return s
    return datetime.fromisoformat(s.replace("Z", "+00:00")).date()


def days_since(delivery, virtual_now):
    return (parse_date(virtual_now) - parse_date(delivery)).days


# Policy v1 constants
RETURN_WINDOW_DAYS = 30
LATE_WINDOW_DAYS = 60
DEFECT_WINDOW_DAYS = 365
LABEL_FEE = 8.00
APPROVAL_LIMIT = 250.00
INCOMPLETE_DEDUCTION = 0.15
RETURNS_IN_90_DAYS_LIMIT = 3


def evaluate_refund(ticket, policy_version="v1"):
    """
    ticket dict keys:
      order_id, price_paid, delivery_date, is_final_sale, is_gift,
      virtual_now, reason, defective, kit_parts (optional),
      returns_last_90_days, has_open_dispute, has_injury, has_legal_threat,
      shipping_fee, returned_all_parts (bool)
    Returns dict: action, amount, rules, requires_approval, hand_to_person, message
    """
    now = ticket["virtual_now"]
    d = days_since(ticket["delivery_date"], now)
    price = float(ticket["price_paid"])
    shipping = float(ticket.get("shipping_fee", 0))
    rules = []
    hand = False

    # R11 hand to person
    if ticket.get("has_injury") or ticket.get("has_legal_threat"):
        return {"action": "hand_to_person", "amount": 0, "rules": ["R11"],
                "requires_approval": False, "hand_to_person": True,
                "message": "Handed to a person (R11)."}
    if ticket.get("has_open_dispute"):
        return {"action": "hand_to_person", "amount": 0, "rules": ["R11"],
                "requires_approval": False, "hand_to_person": True,
                "message": "Handed to a person (R11)."}
    if ticket.get("returns_last_90_days", 0) > RETURNS_IN_90_DAYS_LIMIT:
        return {"action": "hand_to_person", "amount": 0, "rules": ["R11"],
                "requires_approval": False, "hand_to_person": True,
                "message": "Handed to a person (R11)."}

    # R4 final sale unless defective
    if ticket.get("is_final_sale") and not ticket.get("defective"):
        return {"action": "decline", "amount": 0, "rules": ["R4"],
                "requires_approval": False, "hand_to_person": False,
                "message": "Final-sale items cannot be returned (R4)."}

    # R3 defects: 1 year, replacement first
    if ticket.get("defective") and d <= DEFECT_WINDOW_DAYS:
        rules.append("R3")
        amount = price + shipping  # R5: free label, shipping refunded
        rules.append("R5")
        if amount > APPROVAL_LIMIT:
            rules.append("R10")
            return {"action": "request_approval", "amount": round(amount, 2),
                    "rules": rules, "requires_approval": True,
                    "hand_to_person": False,
                    "message": f"Replacement offered; if declined, refund ${amount:.2f}."}
        return {"action": "replacement_or_refund", "amount": round(amount, 2),
                "rules": rules, "requires_approval": False,
                "hand_to_person": False,
                "message": f"Replacement with free label; if declined, refund ${amount:.2f}."}

    # R2 late returns
    if RETURN_WINDOW_DAYS < d <= LATE_WINDOW_DAYS:
        rules.append("R2")
        credit = price - LABEL_FEE
        rules.append("R5")
        if policy_version == "v2":
            credit = round(credit * 1.10, 2)
            rules.append("R2-v2")
        return {"action": "offer_credit_or_exchange", "amount": round(credit, 2),
                "rules": rules, "requires_approval": False,
                "hand_to_person": False,
                "message": f"Store credit ${credit:.2f} or exchange."}

    # After 60 days no return unless R3
    if d > LATE_WINDOW_DAYS:
        return {"action": "decline", "amount": 0, "rules": ["R2"],
                "requires_approval": False, "hand_to_person": False,
                "message": "No return after 60 days (R2)."}

    # R1 within 30 days
    rules.append("R1")
    amount = price - LABEL_FEE
    rules.append("R5")

    # R7 incomplete return
    if not ticket.get("returned_all_parts", True):
        amount = round(amount * (1 - INCOMPLETE_DEDUCTION), 2)
        rules.append("R7")

    # R8 gifts: store credit only
    if ticket.get("is_gift"):
        rules.append("R8")
        return {"action": "store_credit", "amount": round(amount, 2),
                "rules": rules, "requires_approval": False,
                "hand_to_person": False,
                "message": f"Store credit ${amount:.2f} to recipient."}

    # R12 kits
    if ticket.get("kit_parts"):
        kit_price = price
        part_list = ticket["kit_parts"].get("part_list_price", 0)
        sum_list = ticket["kit_parts"].get("sum_list_prices", 1)
        amount = round(kit_price * part_list / sum_list - LABEL_FEE, 2)
        rules.append("R12")
        return {"action": "refund", "amount": amount, "rules": rules,
                "requires_approval": False, "hand_to_person": False,
                "message": f"Refund ${amount:.2f} (R12, R1, R5)."}

    # R10 approval
    approval_limit = 150.00 if policy_version == "v2" else APPROVAL_LIMIT
    if amount > approval_limit:
        rules.append("R10")
        return {"action": "request_approval", "amount": round(amount, 2),
                "rules": rules, "requires_approval": True,
                "hand_to_person": False,
                "message": f"Approval needed for ${amount:.2f} (R1, R5, R10)."}

    return {"action": "refund", "amount": round(amount, 2), "rules": rules,
            "requires_approval": False, "hand_to_person": False,
            "message": f"Refund ${amount:.2f} (R1, R5)."}