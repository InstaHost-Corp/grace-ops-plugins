# GRACE Ops — GitHub Copilot CLI plugin

Installs GRACE Ops into GitHub Copilot CLI as a plugin whose single MCP server
is a **fail-closed entitlement gate**. No GRACE capability is registered unless a
live, tenant-specific entitlement check against the hosted portal passes.

The gate itself is one shared implementation,
`integrations/marketplace/_shared/grace_gate.py`, imported by this server, the
Claude Code marketplace variant (`integrations/marketplace/claude/`) and the
hosted loader (`integrations/plugins/claude-code/loader.py`) so the three cannot
drift apart on entitlement policy.

## Layout

```
.github/plugin/marketplace.json        # marketplace "instahost-grace"
plugins/grace-ops/
├── .plugin/plugin.json                # legacy manifest; mcpServers -> ./.mcp.json
├── .mcp.json                          # stdio MCP server: python3 ${PLUGIN_ROOT}/server.py
├── register-user-config.py            # helper: register the gate as a user-level MCP server
└── server.py                          # the entitlement gate
tests/
├── stub_portal.py                     # local portal stub for the matrix test
└── verify-entitlement.sh              # asserts the full gate matrix
```

Copilot CLI checks the manifest in this order: `.plugin/plugin.json`,
`plugin.json`, `.github/plugin/plugin.json`, `.claude-plugin/plugin.json`. The
marketplace manifest is read from `.github/plugin/marketplace.json` (also
accepted: `marketplace.json`, `.plugin/marketplace.json`,
`.claude-plugin/marketplace.json`).

## Install (local directory source)

```shell
copilot plugin marketplace add /path/to/integrations/marketplace/copilot
copilot plugin install grace-ops@instahost-grace
copilot mcp list            # grace-ops appears under "Plugin servers"
```

## Configuration

The gate reads its configuration from the environment of the Copilot process.
Copilot passes the parent environment through to plugin MCP servers, so export
these before launching `copilot`:

| Variable | Meaning |
|---|---|
| `GRACE_PORTAL_URL` | Hosted portal base URL (HTTPS, or http only for loopback) |
| `GRACE_TENANT_ID` | Tenant to check |
| `GRACE_PORTAL_TOKEN` | Portal bearer token |
| `GRACE_RUNTIME_URL` | GRACE runtime base URL exposed after entitlement passes |
| `GRACE_ENTITLEMENT_ALLOW_HTTP` | Set `1` to allow http **only** for localhost/127.0.0.1/::1 |

`${PLUGIN_ROOT}` is expanded by Copilot CLI in the server's `args` (also available
as `${COPILOT_PLUGIN_ROOT}` / `${CLAUDE_PLUGIN_ROOT}`). Copilot does **not** expand
arbitrary `${VAR}` placeholders from the environment in an MCP config, so the
`.mcp.json` here intentionally declares no `env` block — real environment
variables flow through to the server unchanged.

### Recommended: user-level config with `~/.copilot/mcp-config.json`

Exporting shell variables works but leaks the portal token into every process in
the session. The supported alternative is Copilot's own user-level MCP config,
where the token lives in a `600`-mode file that Copilot reads directly. Use the
bundled helper:

```shell
python3 register-user-config.py \
    --plugin-root /path/to/integrations/marketplace/copilot/plugins/grace-ops \
    --portal-url https://portal.example/ \
    --tenant-id  <tenant> \
    --token      <portal-token> \
    --runtime-url https://runtime.example/
# add --allow-http only for a loopback portal; --dry-run prints the entry with secrets masked
```

This writes (or updates) a `grace-ops` entry in `~/.copilot/mcp-config.json`:

```json
"grace-ops": {
  "type": "local",
  "command": "python3",
  "args": ["/abs/path/plugins/grace-ops/server.py"],
  "env": { "GRACE_PORTAL_URL": "...", "GRACE_TENANT_ID": "...", "GRACE_PORTAL_TOKEN": "...", "GRACE_RUNTIME_URL": "..." },
  "tools": ["*"]
}
```

Confirm with `copilot mcp list` — the server appears under the **User** group.

Why a literal path and not `${PLUGIN_ROOT}`: Copilot expands `${PLUGIN_ROOT}`
(and its `COPILOT_PLUGIN_ROOT` / `CLAUDE_PLUGIN_ROOT` aliases) **only inside a
plugin manifest**. In user-level config those placeholders resolve to nothing
(verified: they are `null`), so the helper writes the absolute path instead.

Note: `copilot mcp add` may refuse local servers with *"The resource is not a
safe regular file"* in some installs. Writing `mcp-config.json` directly — as
this helper does — is the reliable path, and it is the same file `mcp add`
writes to.

If both the plugin's own server and a user-level `grace-ops` entry are present,
prefer one: either the plugin (env from the process, name `grace-ops`) or the
user entry (secrets in config). Do not define the same name twice.

## Gate policy

Entitled (server starts, `grace_status` tool exposed):

- portal mode `ACTIVE`
- portal mode `GRACE_PERIOD`

Denied (server exits non-zero, exposes nothing):

- any other mode (`TRIAL`, `EXPIRED_READ_ONLY`, `REVOKED`, `SUSPENDED`, `PENDING`, …)
- tenant mismatch between request and response
- unknown tenant / portal error / timeout
- incomplete credentials
- non-HTTPS transport other than loopback with the local override

The denial path never echoes the token or portal response body.

## Verify

```shell
bash tests/verify-entitlement.sh
```

Asserts the full matrix (entitled modes pass, denied modes and fail-closed
transport/credential cases exit 2, token not disclosed).

## Proven live in GitHub Copilot CLI

`grace-ops@instahost-grace` was installed into a real Copilot CLI session and
driven through the gate matrix; see `deliverables/grace/issue133-claude-plugin-publish/`
for the recorded E2E evidence.
