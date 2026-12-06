---
status: accepted
---

# OpenShell isolates coding agents

Host landlock/seatbelt profiles (Grok `guarded`, Codex `permissions.guarded`)
still share the host kernel and can read whatever those profiles forget to
deny. Air-gapped VMs without network access also cannot
web-search or fetch GitHub. Coding agents therefore run **inside an OpenShell
sandbox** as the main process (`openshell sandbox create --from <image> --
<harness>`). The host runs the gateway and CLI only.

OpenShell injects credentials from **providers** onto approved endpoints; the
harness does not read host zshrc, other harness configs, or `~/.config/gh`.

As the initial Codex compatibility choice, image startup supplies
`--sandbox danger-full-access` unless user arguments already select a sandbox mode.
The dedicated flag preserves this default when
`codex exec` also receives `-c` configuration overrides. OpenShell enforces isolation without a
second Codex sandbox: the pinned hardened Docker runtime blocks bubblewrap's
namespace creation. No host-security or container-profile relaxation is required.
This default preserves saved Codex configuration; explicit Codex `--sandbox` options
can override it. Commands can access the project's shared trust boundary and
the dedicated subscription login when mounted. Reconsider nested isolation only
after a compatible runtime is verified. See the
[coding guide](../sandboxed-agents.md#codex-isolation-boundary).

**Considered options:** keep tightening host CLI sandboxes; use OpenShell only
as a jail for subprocesses while Grok/Codex stay on the host; run an air-gapped
local VM with no network access.

**Consequences:** Every harness uses a Breakwater custom image containing its
CLI, skills, and shared instructions before the main process starts.
The OpenShell v0.1.3 default has no agent CLI; see the image-delivery decision
in [ADR 0004](0004-project-folder-harness-images-and-rules.md).
