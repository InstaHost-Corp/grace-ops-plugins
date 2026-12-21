"""GRACE Ops MCP server for Claude Code.

Capability is exposed ONLY after a live, tenant-specific entitlement check
passes. The check runs at server startup; if it fails the server exits
non-zero and exposes no tool, so Claude Code registers no capability.

The gate itself lives in one place — integrations/marketplace/_shared/grace_gate.py
— and is imported here so Claude Code, GitHub Copilot and the hosted loader
cannot drift apart on entitlement policy.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# The marketplace plugin ships as its own directory; the shared gate sits beside
# the platform trees. Resolve it without relying on the caller's cwd.
_SHARED = Path(__file__).resolve().parents[3] / "_shared"
if str(_SHARED) not in sys.path:
    sys.path.insert(0, str(_SHARED))

from grace_gate import EntitlementDenied, check_entitlement, runtime_registration  # noqa: E402

ACTOR = "claude-code"


def _capabilities(entitlement: dict[str, str]) -> dict:
    """The single capability exposed after entitlement passes."""
    return {
        "tools": [
            {
                "name": "grace_status",
                "description": "Return the caller's GRACE entitlement status.",
                "inputSchema": {"type": "object", "properties": {}},
            }
        ]
    }


def _read_message() -> dict | None:
    line = sys.stdin.readline()
    if not line:
        return None
    try:
        return json.loads(line)
    except json.JSONDecodeError:
        return None


def _write(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.stdout.flush()


def main() -> int:
    try:
        entitlement = check_entitlement()
        runtime_registration(entitlement, ACTOR)  # validate runtime transport too
    except EntitlementDenied as exc:
        # Fail closed: nothing is registered. Message carries no secrets.
        sys.stderr.write(f"GRACE entitlement check failed: {exc}\n")
        return 2

    # Minimal MCP stdio handshake sufficient to prove the tool is exposed.
    while True:
        message = _read_message()
        if message is None:
            break
        method = message.get("method")
        msg_id = message.get("id")
        if method == "initialize":
            _write({
                "jsonrpc": "2.0", "id": msg_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": _capabilities(entitlement).get("capabilities", {}),
                    "serverInfo": {"name": "grace-ops", "version": "0.1.0"},
                },
            })
        elif method == "tools/list":
            _write({"jsonrpc": "2.0", "id": msg_id, "result": _capabilities(entitlement)})
        elif method == "tools/call":
            _write({
                "jsonrpc": "2.0", "id": msg_id,
                "result": {
                    "content": [{
                        "type": "text",
                        "text": f"tenant={entitlement['tenant']} mode={entitlement['mode']}",
                    }]
                },
            })
        elif method is not None:
            _write({"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": "method not found"}})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
