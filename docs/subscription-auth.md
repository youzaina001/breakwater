# Subscription login reference

Use this for Docker subscriptions with Codex, Grok or Claude Code. For API
keys, follow the [coding guide](sandboxed-agents.md#use-an-api-key-instead).

## Log in once

Build the chosen harness image first. From the Breakwater checkout root, run
**one** matching command:

```bash
./setup coding-login --gateway coding --name login-codex --harness codex
./setup coding-login --gateway coding --name login-grok --harness grok
./setup coding-login --gateway coding --name login-claude --harness claude
```

Complete the displayed browser login on the host. Enter device codes only in
that login flow. No project or gateway provider is attached during login.

The harness saves its session in its private Breakwater home:
`~/.local/state/breakwater/harness-homes/<harness>`. It must belong to UID 1000
and stay outside project folders. Existing host harness homes are not used.

After the expected session file exists, Breakwater removes the login sandbox.
Project launches reuse the saved session. A file-existence check does not prove
the session is still valid; log in again if the service rejects it.

## If a home is already in use

A failed login or kept project sandbox reserves that harness's home. List the
sandboxes, then remove only the one that owns the home after its work is finished:

```bash
openshell --gateway coding sandbox list --names
# Example: remove this only if it is the failed login you intend to discard.
openshell --gateway coding sandbox delete login-codex
```

The reservation also records the gateway and workspace. The launcher's error
identifies them if they differ from this example. If it cannot check the
recorded gateway, it refuses reuse.

Do not delete the sibling `.lock` file or mount the same home manually to bypass
the reservation. One subscription sandbox per harness can own its home.
Different harnesses, and API launches without that home, can run alongside it.

Rebuilding an image updates managed rules and skills at the next startup.
Login files, user-added files and unrelated Claude settings are preserved;
symlinks in managed paths are refused. Removing the home discards its login.
Remove its sandbox before removing a home.

## Pinned commands and endpoints

These match the Linux amd64 binaries in [the artifact lock](../coding/artifacts.json).
Recheck them when upgrading a CLI. Paths below are relative to the sandbox home.

| Harness version | In-sandbox login command | Login files preserved |
| --- | --- | --- |
| Codex 0.159.2 | `codex login --device-auth` | `.codex/auth.json` |
| Grok 1.0.44 (5b807183dd79) | `grok login --oauth --device-auth` | `.grok/auth.json`, `.grok/auth.json.lock`, `.grok/mcp_credentials.json` |
| Claude Code 2.1.283 | `claude auth login` | `.claude/.credentials.json`, `.claude.json` |

| Harness | Authentication hosts (HTTPS) | Subscription inference host |
| --- | --- | --- |
| Codex | `auth.openai.com` | `chatgpt.com` |
| Grok | `auth.x.ai`, `accounts.x.ai` | `cli-chat-proxy.grok.com` |
| Claude Code | `platform.claude.com`, `claude.com`, `claude.ai` | `api.anthropic.com` |

Codex's inference endpoint permits HTTP and WebSocket without method inspection.
Login endpoints use enforced REST read-write. Optional telemetry, downloads and
remote-control services are outside these policies.

Codex login reuse and inference succeeded in the 2026-10-17 check, while
shell execution failed in that session; see [current status](sandboxed-agents.md#current-status).
Other live login flows and instruction loading have not been verified live.

Sources: [OpenAI authentication](https://learn.chatgpt.com/docs/auth),
[pinned Codex device flow](https://github.com/openai/codex/blob/rust-v0.159.2/codex-rs/login/src/device_code_auth.rs),
[Grok enterprise documentation](https://docs.x.ai/build/enterprise),
[Claude network requirements](https://code.claude.com/docs/en/network-config).
