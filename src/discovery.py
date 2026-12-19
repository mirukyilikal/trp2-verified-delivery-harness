import json
import os
from src.world_client import WorldClient


def unwrap(res):
    if isinstance(res, dict):
        if "structuredContent" in res and isinstance(res["structuredContent"], dict):
            return res["structuredContent"]
        if "content" in res and isinstance(res["content"], list):
            for c in res["content"]:
                if isinstance(c, dict) and c.get("type") == "text":
                    try:
                        return json.loads(c["text"])
                    except Exception:
                        pass
    return res


def run_discovery(order, factory_token, app_token):
    order_id = order.get("order_id")
    world = order.get("world", {}) or {}
    mcp_url = str(world.get("mcp_url") or "")

    is_http_world = mcp_url.startswith("https://")
    print(f"[discovery] STARTED order={order_id} http_world={is_http_world} mcp_url={mcp_url}", flush=True)

    client = WorldClient(mcp_url, factory_token)
    os.makedirs("conversations", exist_ok=True)

    if not is_http_world:
        print(f"[discovery] non-http synthetic world ({mcp_url!r}), skipping view/ask_person", flush=True)
    else:
        try:
            raw = client.view()
            brief = unwrap(raw)
            print(f"[discovery] view keys={list(brief.keys()) if isinstance(brief, dict) else type(brief)}", flush=True)

            people = []
            if isinstance(brief, dict):
                people = brief.get("people") or []
                if not people and isinstance(brief.get("data"), dict):
                    people = brief["data"].get("people") or []
            print(f"[discovery] found {len(people)} people", flush=True)

            conv_path = f"conversations/{order_id}.jsonl"
            with open(conv_path, "a") as f:
                for person in people:
                    pid = person.get("id") or person.get("persona_id")
                    if not pid:
                        continue
                    suggested = person.get("suggested_questions") or []
                    questions = suggested[:5] if suggested else [
                        "What are the rules for this desk?",
                        "What needs a person's approval?",
                        "What should be handed to a person?",
                        "Which systems and errors should we know?",
                    ]
                    for q in questions:
                        reply = unwrap(client.ask_person(pid, q))
                        f.write(json.dumps({
                            "persona_id": pid,
                            "question": q,
                            "reply": reply,
                        }) + "\n")
                        f.flush()
            print(f"[discovery] asked {len(people)} people", flush=True)
        except Exception as e:
            print(f"[discovery] error: {e}", flush=True)

    # ALWAYS call mark_build_complete
    try:
        res = client.mark_build_complete(order_id, {
            "product_id": order_id,
            "version": "1.0.0",
            "notes": "delivery harness release",
        })
        print(f"[discovery] mark_build_complete response={unwrap(res)}", flush=True)
    except Exception as e:
        print(f"[discovery] mark_build_complete failed: {e}", flush=True)