"""A Codex statusline provider using newline-delimited MCP over stdio."""

import json
import sys
from datetime import datetime


URI = "ui://usage-footer/footer"
TOOL = {
    "name": "statusline",
    "title": "Usage and resets",
    "description": "Show the current model, usage, cost and reset times in the Codex footer.",
    "inputSchema": {"type": "object", "properties": {}},
    "_meta": {
        "openai/ui": {"entrypoints": [{"type": "statusline", "resourceUri": URI}]}
    },
}


def render(state):
    thread = state.get("thread") or {}
    model = thread.get("model") or {}
    title = model.get("display_name") or model.get("id") or "Codex"
    if effort := model.get("reasoning_level"):
        title += f" ({effort})"
    fields = [title]
    usage = thread.get("usage") or {}
    context = usage.get("context") or {}
    used = context.get("used_tokens")
    capacity = context.get("context_window_size")
    if used is not None:
        size = f"{used}/{capacity}" if capacity else str(used)
        fields.append(f"in: {size} tokens")
    elif context.get("used_percentage") is not None:
        fields.append(f"in: {context['used_percentage']:.0f}%")

    cost = (usage.get("cost") or {}).get("total_cost_usd")
    summary = f"USD {cost:.2f}" if cost is not None else "USD —"
    total = usage.get("total") or {}
    if total:
        inputs = total.get("total_input_tokens")
        cached = total.get("cache_read_input_tokens")
        output = total.get("output_tokens")
        # Cache reads are already included in total input.
        fresh = inputs - cached if inputs is not None and cached is not None else None
        counts = [str(n) if n is not None else "—" for n in (fresh, cached, output)]
        summary += f" ({counts[0]} + {counts[1]} / {counts[2]} tokens)"

    limits = (state.get("account") or {}).get("rate_limits") or []
    default = limits[0] if len(limits) == 1 else {}
    quota = next((item for item in limits if item.get("limit_id") == "codex"), default)
    windows = {}
    for key in ("primary_limit", "secondary_limit"):
        window = quota.get(key) or {}
        windows[window.get("window_minutes")] = window
    for minutes, label, fmt in [(300, "5h", "%H:%M"), (10080, "7d", "%a %H:%M")]:
        window = windows.get(minutes, {})
        used = window.get("used_percent")
        if used is None:
            continue
        field = f"{label}: {used:.0f}%"
        reset = window.get("resets_at")
        if reset is not None:
            field += f" (resets {datetime.fromtimestamp(reset).strftime(fmt)})"
        fields.append(field)
    fields.append(summary)
    return {"type": "text", "children": [" | ".join(fields)]}


def respond(method, params):
    if method == "initialize":
        return {
            "protocolVersion": "2025-06-18",
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": "usage-footer", "version": "1.0"},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call":
        if params.get("name") != TOOL["name"]:
            raise ValueError("Unknown tool name")
        return {
            "content": [{"type": "text", "text": f"The statusline resource is {URI}."}]
        }
    if method == "resources/list":
        return {
            "resources": [
                {"name": "footer", "uri": URI, "mimeType": "application/json"}
            ]
        }
    if method == "resources/templates/list":
        return {"resourceTemplates": []}
    if method == "resources/read":
        if params.get("uri") != URI:
            raise ValueError("Unknown resource URI")
        state = params.get("_meta", {}).get("com.openai/codex-statusline-state", {})
        return {
            "contents": [
                {
                    "uri": URI,
                    "mimeType": "application/json",
                    "text": json.dumps(render(state), ensure_ascii=False),
                }
            ]
        }
    raise KeyError(method)


def main():
    for line in sys.stdin.buffer:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or not isinstance(
                request.get("method"), str
            ):
                reply["error"] = {"code": -32600, "message": "Invalid request"}
            elif "id" not in request:
                continue
            else:
                reply["id"] = request["id"]
                reply["result"] = respond(request["method"], request.get("params", {}))
        except json.JSONDecodeError:
            reply["error"] = {"code": -32700, "message": "Parse error"}
        except KeyError:
            reply["error"] = {"code": -32601, "message": "Method not found"}
        except (TypeError, ValueError, AttributeError):
            reply["error"] = {"code": -32602, "message": "Invalid parameters"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()
