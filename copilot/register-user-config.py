#!/usr/bin/env python3
"""Register the GRACE Ops gate as a Copilot CLI *user-level* MCP server.

Copilot CLI reads user-level MCP servers from ~/.copilot/mcp-config.json, where
secrets live and are passed to the server via its `env` block. Because
`${PLUGIN_ROOT}` is only expanded inside *plugin* manifests (verified — it is
null in user config), this helper writes a **literal path** to the plugin's
server.py, together with the GRACE_* values, so no shell exports are required.

Usage:
    python3 register-user-config.py \
        --plugin-root /path/to/integrations/marketplace/copilot/plugins/grace-ops \
        --portal-url https://portal.example/ \
        --tenant-id  <tenant> \
        --token      <portal-token> \
        [--runtime-url https://runtime.example/] \
        [--allow-http] \
        [--name grace-ops] \
        [--config ~/.copilot/mcp-config.json] \
        [--dry-run]

The written entry has the same shape Copilot itself uses for local servers:

    "grace-ops": {
      "type": "local",
      "command": "python3",
      "args": ["<plugin-root>/server.py"],
      "env": { "GRACE_PORTAL_URL": "...", ... },
      "tools": ["*"]
    }

Values are never printed back. Pass --dry-run to preview with secrets masked.

NOTE: `copilot mcp add` currently rejects local servers with
"The resource is not a safe regular file" in some installs; writing the config
file directly (as this helper does) is the reliable path.
"""
from __future__ import annotations

import argparse
import json
import os
import sys


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plugin-root", required=True, help="Path to the grace-ops plugin dir (contains server.py)")
    ap.add_argument("--portal-url", required=True)
    ap.add_argument("--tenant-id", required=True)
    ap.add_argument("--token", required=True)
    ap.add_argument("--runtime-url", default="")
    ap.add_argument("--allow-http", action="store_true", help="Set GRACE_ENTITLEMENT_ALLOW_HTTP=1 (loopback only)")
    ap.add_argument("--name", default="grace-ops")
    ap.add_argument("--config", default=os.path.expanduser("~/.copilot/mcp-config.json"))
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_args(argv)


def build_entry(args) -> dict:
    server = os.path.join(os.path.abspath(os.path.expanduser(args.plugin_root)), "server.py")
    if not os.path.isfile(server):
        sys.exit(f"error: server.py not found at {server}")
    env = {
        "GRACE_PORTAL_URL": args.portal_url,
        "GRACE_TENANT_ID": args.tenant_id,
        "GRACE_PORTAL_TOKEN": args.token,
    }
    if args.runtime_url:
        env["GRACE_RUNTIME_URL"] = args.runtime_url
    if args.allow_http:
        env["GRACE_ENTITLEMENT_ALLOW_HTTP"] = "1"
    return {
        "type": "local",
        "command": "python3",
        "args": [server],
        "env": env,
        "tools": ["*"],
    }


def main(argv=None) -> int:
    args = parse_args(argv)
    entry = build_entry(args)

    if args.dry_run:
        masked = dict(entry)
        masked["env"] = {k: "***" for k in entry["env"]}
        print(json.dumps({args.name: masked}, indent=2))
        return 0

    cfg = os.path.expanduser(args.config)
    data = {"mcpServers": {}}
    if os.path.isfile(cfg):
        with open(cfg) as f:
            data = json.load(f)
        data.setdefault("mcpServers", {})
    data["mcpServers"][args.name] = entry
    os.makedirs(os.path.dirname(cfg), exist_ok=True)
    tmp = cfg + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2)
    os.chmod(tmp, 0o600)
    os.replace(tmp, cfg)
    print(f"Registered MCP server '{args.name}' in {cfg}")
    print("Verify with:  copilot mcp list   (look for it under the User group)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
