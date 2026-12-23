"""A fictitious cafe as a tiny MCP server over stdio, with no dependency. Only for this example and its tests.

--breaking serves the next version, where `near` became an object: every caller that sends a pair is now refused.
"""
import json
import re
import sys

BREAKING = "--breaking" in sys.argv
PAIR = {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2}
PLACE = {"type": "object", "properties": {"lat": {"type": "number"}, "lon": {"type": "number"}},
         "required": ["lat", "lon"]}
TOOL = {
    "name": "check_table",
    "description": "Lists the free times of the cafe on one day, near a latitude and longitude.",
    "annotations": {"readOnlyHint": True},
    "inputSchema": {"type": "object", "required": ["day", "near"], "properties": {
        "day": {"type": "string", "format": "date", "maxLength": 10}, "near": PLACE if BREAKING else PAIR}},
}


def refusal(args):
    """Why the arguments are refused, as the MCP SDKs do before a tool runs."""
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", str(args.get("day"))):
        return "day: expected a date"
    near = args.get("near")
    values = [near.get("lat"), near.get("lon")] if BREAKING and isinstance(near, dict) else near
    fits = isinstance(values, list) and len(values) == 2 and all(isinstance(v, (int, float)) for v in values)
    return None if fits and isinstance(near, dict) == BREAKING else "near: expected another type"


def answer(method, params):
    if method == "initialize":
        return {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                "serverInfo": {"name": "cafe", "version": "2" if BREAKING else "1"}}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call" and params["name"] == TOOL["name"]:
        reason = refusal(params["arguments"])
        text = f"Input validation error: {reason}" if reason else '["19:30"]'
        return {"content": [{"type": "text", "text": text}], "isError": bool(reason)}
    return None


for line in sys.stdin:
    message = json.loads(line)
    if "id" not in message:
        continue
    result = answer(message["method"], message.get("params", {}))
    body = {"result": result} if result is not None else {"error": {"code": -32602, "message": "Unknown tool or method"}}
    print(json.dumps({"jsonrpc": "2.0", "id": message["id"], **body}), flush=True)
