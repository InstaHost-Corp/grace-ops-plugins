# GRACE Ops — Claude Code plugin marketplace

An installable Claude Code plugin that exposes GRACE Ops capability **only after a
live, tenant-specific entitlement check passes**. Nothing is exposed before the
check succeeds.

## Install

```bash
claude plugin marketplace add <this-directory-or-repo>
claude plugin install grace-ops@instahost-grace \
  --config portal_url=https://<portal> \
  --config tenant_id=<tenant> \
  --config portal_token=<token> \
  --config runtime_url=https://<runtime>
```

`allow_http=1` is for local testing only; it permits `http://` solely for
`localhost`/`127.0.0.1`/`::1`.

## Layout

```
.claude-plugin/marketplace.json      marketplace definition
plugins/grace-ops/.claude-plugin/plugin.json   plugin manifest (declares the MCP server + userConfig)
plugins/grace-ops/server.py          MCP stdio server; enforces the entitlement gate
tests/stub_portal.py                 local stub portal for the entitlement matrix
tests/verify-entitlement.sh          runs the entitlement matrix end-to-end
```

## Entitlement gate

`server.py` performs the check at startup and, on any failure, exits non-zero
without exposing a tool. Claude Code then registers no MCP server and no
capability — the plugin shows as `✗ Failed to connect`.

- Transport: HTTPS required; HTTP only for loopback with `GRACE_ENTITLEMENT_ALLOW_HTTP=1`.
- Entitled modes: `ACTIVE`, `GRACE_PERIOD` only.
- Tenant: the response tenant must equal the configured tenant.
- Fail closed on any error, with no credential in the failure message.

## Verify

```bash
bash tests/verify-entitlement.sh
```

Runs against a local stub portal and asserts entitled tenants connect while
`TRIAL`, `EXPIRED_READ_ONLY`, `REVOKED`, unknown tenants, incomplete
credentials, and insecure transport all fail closed, and that the token is not
disclosed on denial.

## Status

Proprietary. Publication to a public distribution channel is gated on owner
approval; see `deliverables/grace/issue133-claude-plugin-publish/`.
