# Breakwater

Breakwater generates the host Docker OpenShell gateway configuration, policies,
provider profiles, and custom harness images used to run sandboxed coding
agents. This glossary is that product language.

## Language

**Breakwater**:
The repository you clone on a fresh machine. It produces the Docker OpenShell
gateway profile, harness image recipes, shared instructions, and the add-harness
checklist.
_Avoid_: OpenShell, boilerplate-only

**OpenShell**:
An open-source agent sandbox runtime (CNCF, Apache-2.0, `ai-openshell/openshell`): gateway, policy, providers, and sandboxes.
Breakwater configures and documents it; it does not replace it.
_Avoid_: Breakwater, Docker

**Sandbox**:
One OpenShell Docker compute instance whose main process is a harness CLI.
_Avoid_: a host landlock profile, a Docker image

**Harness**:
A coding-agent CLI that can be the sandbox main process (Grok, Codex, Muse,
Kilo, Claude Code, or a later CLI added through the checklist).
_Avoid_: agent (unqualified), model, provider

**Shared instructions**:
Breakwater's reviewed default workflow rules baked into every harness image,
loaded alongside each repository's project rules.
_Avoid_: host dotfiles, sandbox policy, repository rules

**Stock image**:
OpenShell's unmodified default sandbox image, without an installed coding-agent
CLI.
_Avoid_: base image (the thin image used only for custom harnesses)

**Custom image**:
An image built by Breakwater for one harness, containing its CLI, skills,
and shared instructions.
_Avoid_: stock image, the OpenShell image

**Gateway**:
The OpenShell control process on the host. It holds providers, enforces
policy, and starts sandboxes.
_Avoid_: the sandbox

**Provider**:
A named API credential in the gateway, injected only onto approved endpoints.
Created interactively after setup. Never stored in git or in an image.
_Avoid_: API key file, `.env`, zshrc export

**Subscription home**:
A persistent private home for one harness's sandbox login and session state.
Separate from the host's existing harness homes and from project files.
_Avoid_: host credentials, provider, shared project folder

**Compute driver**:
The runtime the gateway uses: Docker (the sole compute driver configured by
Breakwater, binding one unique project folder).
_Avoid_: sandbox

**Unique project folder**:
A credential-free home for one project, containing its `.bare` clone and all
worktrees. It is the shared trust boundary for agents working on that project.
_Avoid_: `$HOME`, `~/workdir/projects` as a whole, a scattered worktree

**Bare clone**:
The git directory `.bare` inside the unique project folder. Worktrees attach
to it.
_Avoid_: the main worktree, `origin`

**Worktree**:
A task's checkout inside the unique project folder, attached to that project's
bare clone.
_Avoid_: clone, branch folder on another disk root
