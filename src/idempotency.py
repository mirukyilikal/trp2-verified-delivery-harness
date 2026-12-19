import json
import os
import threading


class IdempotencyStore:
    """Dedup for request_id, message_id, order_id. Thread-safe, file-backed."""

    def __init__(self, path="idempotency_store.json"):
        self.path = path
        self._lock = threading.Lock()
        self._orders = set()
        self._deliveries = {}
        self._messages = set()
        self._load()

    def _load(self):
        if os.path.exists(self.path):
            with open(self.path) as f:
                data = json.load(f)
            self._orders = set(data.get("orders", []))
            self._deliveries = data.get("deliveries", {})
            self._messages = set(data.get("messages", []))

    def _save(self):
        with open(self.path, "w") as f:
            json.dump({
                "orders": list(self._orders),
                "deliveries": self._deliveries,
                "messages": list(self._messages),
            }, f)

    def has_order(self, order_id):
        with self._lock:
            return order_id in self._orders

    def mark_order(self, order_id):
        with self._lock:
            self._orders.add(order_id)
            self._save()

    def has_delivery(self, request_id):
        with self._lock:
            return request_id in self._deliveries

    def get_delivery(self, request_id):
        with self._lock:
            return self._deliveries.get(request_id)

    def set_delivery(self, request_id, result):
        with self._lock:
            self._deliveries[request_id] = result
            self._save()

    def has_message(self, message_id):
        with self._lock:
            return message_id in self._messages

    def mark_message(self, message_id):
        with self._lock:
            self._messages.add(message_id)
            self._save()