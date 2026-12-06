---
status: accepted
---

# Breakwater bootstraps subscription logins and interactive API providers

A new machine clones **Breakwater**, not a second wrapper repo and not a
gist of OpenShell commands. Setup installs pinned OpenShell, writes the Docker
gateway profile (`docker.toml`), and does not bake credentials. (Per
[ADR 0005](0005-docker-only-openshell-public-scope.md), the public repository
ships the Docker coding profile only.)

For API mode, each service is `openshell provider create` in a host
terminal (xAI, Anthropic, OpenRouter, GitHub, and each extra harness’s
provider). The gateway stores the secret. gateway.toml must not grow
`[credentials.*]`. Keys do not go in zshrc, images, or the sandbox
filesystem.

Docker Codex, Grok and Claude use subscriptions by default. Their first login
is a separate attached sandbox launch. The harness writes its session into a
private Breakwater home, separate from existing host credentials. Project
launches reuse that home. A flag selects API mode without mounting it.
Kilo and Muse remain API-only.

This permits harness-managed OAuth login files in the dedicated subscription
home. Raw API keys still stay in the gateway. GitHub remains a gateway provider.
Subscription login attaches no providers. Successful login removes its sandbox;
failed login stays until removed and reserves the home. The [runbook](../sandboxed-agents.md)
and [auth pins](../subscription-auth.md) specify the commands and endpoints.

**Considered options:** a separate `openshell-agents` repo; env-var
copy-then-unset; password-manager helper; keys inside the sandbox.

**Consequences:** Adding a harness includes its authentication modes, required
provider names, and any pinned login hosts and files. Live subscription login,
provider readiness, and hosted verification remain separate operator checks.
