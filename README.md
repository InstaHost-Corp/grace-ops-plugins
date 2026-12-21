# GRACE Ops plugins

Published plugin marketplace for **GRACE Ops** capability, installable by
[Claude Code](https://claude.com/claude-code) and GitHub Copilot CLI.

This repository is the **distribution channel**: the plugin trees here are
vendor-copied from the audited source of truth and are what clients install
from. Do not edit them here — changes flow source → this repo at release time.

## Plugins

| Platform | Marketplace | Install |
|---|---|---|
| Claude Code | `claude/.claude-plugin/marketplace.json` | add this marketplace, then install `grace-ops` |
| Copilot CLI | `copilot/.github/plugin/marketplace.json` | add this marketplace, then install `grace-ops` |

Both plugins expose capability **only after a live, tenant-specific entitlement
check against the GRACE portal passes**. The check fails closed: any transport,
credential or entitlement failure registers *no* tools.

## Status

`in_development` — not yet released. See the source repository's
`docs/cx/plugin-releases.json` for the lifecycle state and gate evidence.
