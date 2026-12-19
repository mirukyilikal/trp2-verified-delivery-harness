import json
import time
import requests
from src.handlers import (
    handle_describe,
    handle_submit_order,
    handle_deliver,
    handle_order_status,
)


class RelayClient:
    def __init__(self, relay_url, relay_key):
        self.url = relay_url
        self.session = requests.Session()
        self.headers = {
            "Authorization": f"Bearer {relay_key}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }

    def _call(self, tool_name, arguments=None):
        body = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments or {}},
        }
        timeout = 25 if tool_name == "endpoint_inbox_next" else 10
        start = time.time()

        try:
            with self.session.post(
                self.url,
                headers=self.headers,
                json=body,
                timeout=(10, timeout),
                stream=True,
            ) as r:
                if r.status_code != 200:
                    print(f"[relay] {tool_name} status={r.status_code}", flush=True)
                r.raise_for_status()

                ctype = (r.headers.get("Content-Type") or "").lower()
                raw_text = ""

                if "text/event-stream" in ctype:
                    for line in r.iter_lines(decode_unicode=True):
                        if line and line.startswith("data:"):
                            raw_text = line[len("data:"):].strip()
                            break
                else:
                    raw_text = r.text
        except requests.exceptions.ReadTimeout:
            if tool_name == "endpoint_inbox_next":
                return {"item": None}
            raise

        elapsed = time.time() - start
        if elapsed > 4 and tool_name != "endpoint_inbox_next":
            print(f"[relay] SLOW {tool_name} took {elapsed:.1f}s", flush=True)

        try:
            data = json.loads(raw_text) if raw_text else {}
        except Exception as e:
            print(f"[relay] {tool_name} JSON parse error: {e}", flush=True)
            return {}

        result = data.get("result", data)
        if isinstance(result, dict) and "structuredContent" in result:
            sc = result["structuredContent"]
            if isinstance(sc, dict):
                return sc
        if isinstance(result, dict) and "content" in result:
            for c in result["content"]:
                if isinstance(c, dict) and c.get("type") == "text":
                    try:
                        return json.loads(c["text"])
                    except Exception:
                        pass
        return result

    def _call_retry(self, tool_name, arguments, retries=2):
        last = None
        for i in range(retries):
            try:
                return self._call(tool_name, arguments)
            except Exception as e:
                last = e
                print(f"[relay] {tool_name} retry {i+1} failed: {e}", flush=True)
                time.sleep(0.5)
        raise last

    def poll_once(self):
        item_wrap = self._call("endpoint_inbox_next", {"wait_s": 20})
        if not isinstance(item_wrap, dict):
            return
        item = item_wrap.get("item")
        if not isinstance(item, dict) or "message_id" not in item:
            return

        msg_id = item["message_id"]
        kind = item.get("kind")
        print(f"[relay] got item kind={kind} id={msg_id}", flush=True)

        t0 = time.time()
        self._call_retry("endpoint_inbox_ack", {"message_id": msg_id})
        print(f"[relay] ack took {time.time() - t0:.2f}s", flush=True)

        t1 = time.time()
        try:
            output = self._handle(kind, item)
        except Exception as e:
            print(f"[relay] handler error: {e}", flush=True)
            output = {"error": str(e)}
        print(f"[relay] handle took {time.time() - t1:.2f}s", flush=True)

        if not isinstance(output, dict):
            output = {"value": str(output)}

        t2 = time.time()
        print(f"[relay] replying to {msg_id}", flush=True)
        self._call_retry("endpoint_reply", {"message_id": msg_id, "output": output})
        print(f"[relay] reply took {time.time() - t2:.2f}s", flush=True)

    def _handle(self, kind, item):
        if kind == "health":
            return handle_describe()
        if kind == "call":
            tool = item.get("tool")
            args = item.get("arguments") or item.get("args") or {}
            if not isinstance(args, dict):
                args = {}
            if tool == "describe":
                return handle_describe()
            if tool == "submit_order":
                print(f"[relay] submit_order args={json.dumps(args)[:1500]}", flush=True)
                return handle_submit_order(args)
            if tool == "deliver":
                return handle_deliver(args)
            if tool == "order_status":
                return handle_order_status(args)
            return {"error": f"unknown tool {tool}"}
        if kind == "webhook":
            return {"ok": True}
        return {"ok": True}

    def run_forever(self):
        while True:
            try:
                self.poll_once()
            except Exception as e:
                print(f"poll error: {e}", flush=True)
                time.sleep(5)


if __name__ == "__main__":
    import os

    relay_url = os.environ.get("RELAY_URL", "")
    relay_key = os.environ.get("RELAY_KEY", "")
    if not relay_url or not relay_key:
        raise SystemExit("RELAY_URL and RELAY_KEY must be set")
    client = RelayClient(relay_url, relay_key)
    client.run_forever()