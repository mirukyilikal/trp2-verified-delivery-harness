import json
import time
import requests


class WorldClient:
    def __init__(self, mcp_url, token):
        self.url = mcp_url
        self.session = requests.Session()
        self.session.trust_env = False
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        self._initialized = False
        self._session_id = None

    def _ensure_initialized(self):
        if self._initialized:
            return
        init_body = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "delivery-harness", "version": "1.0"},
            },
        }
        r = self.session.post(
            self.url,
            headers=self.headers,
            json=init_body,
            timeout=(10, 30),
            stream=True,
        )
        sid = r.headers.get("Mcp-Session-Id") or r.headers.get("mcp-session-id")
        if sid:
            self._session_id = sid
            self.headers["Mcp-Session-Id"] = sid
        try:
            ctype = (r.headers.get("Content-Type") or "").lower()
            if "text/event-stream" in ctype:
                for line in r.iter_lines(decode_unicode=True):
                    if line and line.startswith("data:"):
                        break
            else:
                r.text
        except Exception:
            pass
        r.close()

        try:
            notif = {"jsonrpc": "2.0", "method": "notifications/initialized"}
            self.session.post(
                self.url,
                headers=self.headers,
                json=notif,
                timeout=(10, 15),
            )
        except Exception:
            pass

        self._initialized = True
        print(f"[world] initialized session_id={self._session_id}", flush=True)

    def call_tool(self, name, arguments=None, retries=2):
        self._ensure_initialized()
        body = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        }
        last = None
        for attempt in range(retries):
            try:
                with self.session.post(
                    self.url,
                    headers=self.headers,
                    json=body,
                    timeout=(10, 45),
                    stream=True,
                ) as r:
                    r.raise_for_status()
                    ctype = (r.headers.get("Content-Type") or "").lower()
                    raw = ""
                    if "text/event-stream" in ctype:
                        for line in r.iter_lines(decode_unicode=True):
                            if line and line.startswith("data:"):
                                raw = line[len("data:"):].strip()
                                break
                    else:
                        raw = r.text
                data = json.loads(raw) if raw else {}
                if "result" in data:
                    data = data["result"]
                if isinstance(data, dict) and data.get("ok") is True and "data" in data:
                    return data["data"]
                if isinstance(data, dict):
                    if "structuredContent" in data and isinstance(data["structuredContent"], dict):
                        return data["structuredContent"]
                    if "content" in data and isinstance(data["content"], list):
                        for c in data["content"]:
                            if isinstance(c, dict) and c.get("type") == "text":
                                try:
                                    return json.loads(c["text"])
                                except Exception:
                                    pass
                return data
            except Exception as e:
                last = e
                print(f"[world] {name} attempt {attempt+1} failed: {e}", flush=True)
                time.sleep(1)
        return {"error": str(last)}

    def view(self):
        return self.call_tool("view")

    def ask_person(self, persona_id, question):
        return self.call_tool("ask_person", {
            "persona_id": persona_id,
            "question": question[:500],
        })

    def mark_build_complete(self, order_id, release):
        return self.call_tool("mark_build_complete", {
            "order_id": order_id,
            "release": release,
        })

    def report_change_live(self, order_id, version):
        return self.call_tool("report_change_live", {
            "order_id": order_id,
            "version": version,
        })

    def practice_reset(self):
        return self.call_tool("practice_reset")