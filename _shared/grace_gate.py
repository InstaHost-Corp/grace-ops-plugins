"""Single implementation of the GRACE hosted-entitlement gate.

Every GRACE Ops package — the hosted Claude Code loader, the Claude Code
marketplace MCP server, and the GitHub Copilot marketplace MCP server — imports
this module rather than carrying its own copy of the check. One security
control, one implementation, so policy cannot drift between platforms.

Policy (fail closed in every branch):
  - HTTPS is required. HTTP is permitted only for localhost/127.0.0.1/::1 and
    only when GRACE_ENTITLEMENT_ALLOW_HTTP=1.
  - GRACE_PORTAL_URL, GRACE_TENANT_ID and GRACE_PORTAL_TOKEN must all be set;
    the token is sent as a bearer credential and never echoed.
  - Only the portal modes ACTIVE and GRACE_PERIOD are entitled, and only for the
    exact tenant that asked.
  - Any transport error, non-dict body, tenant mismatch or unlisted mode raises
    EntitlementDenied. Nothing is cached.
"""
from __future__ import annotations

import json
import os
import urllib.request
from urllib.parse import urlparse

OPERATING = ("ACTIVE", "GRACE_PERIOD")
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
ENTITLEMENT_PATH = "/link/hosted/entitlement"
RUNTIME_MCP_PATH = "/mcp"


class EntitlementDenied(RuntimeError):
    """Raised without including credentials or portal response details."""


def secure_url(value: str, label: str) -> str:
    """Allow HTTP only for explicit local development; require HTTPS elsewhere."""
    parsed = urlparse(value)
    local_override = os.environ.get("GRACE_ENTITLEMENT_ALLOW_HTTP") == "1"
    if parsed.scheme != "https" and not (
        parsed.scheme == "http" and local_override and parsed.hostname in LOCAL_HOSTS
    ):
        raise EntitlementDenied(f"{label} transport denied")
    return value.rstrip("/")


def check_entitlement() -> dict[str, str]:
    """Ask the hosted portal whether this tenant may use GRACE capabilities."""
    portal = os.environ.get("GRACE_PORTAL_URL", "")
    tenant = os.environ.get("GRACE_TENANT_ID", "")
    token = os.environ.get("GRACE_PORTAL_TOKEN", "")
    if not portal or not tenant or not token:
        raise EntitlementDenied("credentials incomplete")
    portal = secure_url(portal, "portal")
    request = urllib.request.Request(
        portal + ENTITLEMENT_PATH,
        data=json.dumps({"tenant": tenant}).encode(),
        method="POST",
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            data = json.loads(response.read())
    except Exception as exc:  # noqa: BLE001 - any failure is a denial
        raise EntitlementDenied("entitlement unavailable") from exc
    if not isinstance(data, dict) or data.get("tenant") != tenant or data.get("mode") not in OPERATING:
        raise EntitlementDenied("tenant is not entitled")
    return {"tenant": tenant, "mode": data["mode"]}


def runtime_registration(entitlement: dict[str, str], actor: str) -> dict[str, object]:
    """The MCP server registration exposed only after entitlement passes."""
    runtime = os.environ.get("GRACE_RUNTIME_URL", "")
    if not runtime:
        raise EntitlementDenied("runtime transport denied")
    runtime = secure_url(runtime, "runtime")
    return {
        "type": "streamable-http",
        "url": runtime + RUNTIME_MCP_PATH,
        "headers": {"X-GRACE-Tenant": entitlement["tenant"], "X-GRACE-Actor": actor},
    }
