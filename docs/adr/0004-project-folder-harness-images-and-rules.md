---
status: accepted
---

# Unique project folder, harness images, and shared instructions

Each project lives in `$PROJECTS/<name>/` with a `.bare` clone and all
worktrees inside that folder. A coding sandbox bind-mounts **that folder
only**. Existing scattered worktrees on a workstation are outside this
repository's automated setup.

Docker subscription mode additionally mounts the selected harness's dedicated
Breakwater home onto `/home/sandbox`. Its host path is
`~/.local/state/breakwater/harness-homes/<harness>`, outside the project. It starts
empty and is populated only by the in-sandbox login and image-managed refresh.
The host's existing harness homes remain unmounted. API mode mounts only the
project without the subscription home.

The project is one **shared trust boundary**. Assign each task a separate
worktree and start its harness there. Agents working on the same project are
trusted peers: every coding sandbox can modify sibling worktrees and shared Git metadata
in `.bare`. Worktrees organize concurrent tasks; they provide no isolation
between those agents. Accept that a misbehaving agent could damage another
task's changes or the project's shared repository metadata.

The entire unique project folder must remain **credential-free**, including
ignored files, sibling worktrees, and Git history in the bare clone. Credentials
stay outside that folder; API services use gateway providers and subscription
sessions use the separate Breakwater home. Existing
projects containing credentials need preparation before mounting. `.gitignore`
does not hide files from a bind mount. Keep the live folder mount without adding
a filtered workspace or synchronization layer.

The launcher must **refuse** to start a sandbox when a **filename-only**
preflight finds a common credential-file name anywhere in the project folder.
This check must not read file contents. The project owner remains responsible
for credentials under other names or in Git history, and for keeping the folder
credential-free while it is mounted. `coding-project-check` and `coding-launch`
implement this preflight.

Allow only the exact template filenames `.env.example`, `.env.sample`, and
`.env.template` as exceptions to the credential filename check. These files must
contain placeholders, never real credentials; their contents are not checked.
The owner is responsible for this even when a filename is exempt. This preserves
project configuration examples without a general template-name exception.

Compare file basenames throughout the project folder against this fixed list:

- `.env` and `.env.*`, except the three exact template names above.
- `.netrc`, `.npmrc`, and `.pypirc`.
- `id_rsa`, `id_dsa`, `id_ecdsa`, and `id_ed25519`.
- `*.pem`, `*.key`, `*.p12`, and `*.pfx`.

These names are blocked even when a file contains harmless configuration or a
public certificate. The owner must rename or move such files before launch;
there are no other filename exceptions. Files under other names and credentials
in Git history remain the owner's responsibility.

Build **one custom image per harness**, including Claude Code, Codex, Grok,
Muse, and Kilo. Each image derives from the thin shared base (git, gh, Python,
and RTK), installs only its pinned harness CLI, and bakes in that harness's
required skills and Breakwater's shared instructions. This makes the files
available before the harness starts as the sandbox's main process. Changes to
the CLI, skills, or shared instructions require an image rebuild.

OpenShell v0.1.3's default image has **no agent CLI**. The pin also rejects
creation-time uploads combined with a custom main command because uploads
complete after that process starts. Baking the files into the image preserves
the main-process decision; the alternative scratch/upload/`sandbox exec` flow
would launch the harness as a separate process.
Sources: [pinned image/startup documentation](https://github.com/ai-openshell/openshell/blob/e1f3c82caa3ed3b65de22889ae7ef32a774878ef/docs/how-it-works/sandboxes/overview.mdx)
and [CLI validation](https://github.com/ai-openshell/openshell/blob/e1f3c82caa3ed3b65de22889ae7ef32a774878ef/crates/openshell-cli/src/run.rs).

Adding a harness follows `docs/add-harness.md`: image, policy allowlist, provider
names, skills, shared instructions, and create command. No secrets in the image.

Repo `AGENTS.md` in the mounted worktree is the project rules. Personal
`~/.agents` is **not** mounted. Skills the harness needs are baked into
its image so a fresh machine does not copy a home directory.

Breakwater also carries a small, reviewed, version-controlled set of **shared instructions**
covering the personal worktree, review, and no-remote-write workflow. Each harness
must load these alongside the repository's `AGENTS.md`. Changes to the shared
instructions go through Breakwater; no live copy or mount of host `~/.agents` is
used. The portable text is [shared-instructions.md](../shared-instructions.md):
communication, RTK, worktrees, checks, durable evidence, review/handoff, and action
limits. It contains the required workflow guidance without host memory, private
notes, or machine-specific paths. These instructions guide agent behavior; they
do not enforce sandbox permissions. Each image must use its harness's supported
instruction-loading mechanism. `coding-image-context` implements these paths;
the [runbook](../sandboxed-agents.md) records their locations and the required
fresh-session runtime checks.

**Considered options:** one image with every CLI; install the CLI at
sandbox create time from the vendor script; bind-mount `~/.agents`;
relying on unmodified upstream images.
For project credentials: a filtered workspace, a manual-only prerequisite,
or scanning file contents and Git history.
For concurrent tasks: isolating each worktree with a different storage and
mount design instead of trusting agents within one project.
For workflow rules: requiring every repository to repeat the personal rules
instead of maintaining shared instructions in Breakwater.
For delivery: creating a scratch sandbox, uploading instructions, then starting
the harness through `sandbox exec`; rejected to keep the harness as main process.

**Consequences:** Image rebuilds pick up shared instruction, skill, or CLI changes.
Harness home configuration stays in its sandbox; project files remain shared.
For Docker subscriptions, that home persists between sandboxes of the same
harness. One sandbox reserves it at a time. The host file lock and saved
gateway/workspace/name reservation prevent concurrent reuse, including after
a failed login. Kept project sandboxes and failed login sandboxes must be
removed before reuse. Different harness homes remain independent.

Each subscription startup restores rules and skills from a root-owned image
template under `/opt/breakwater`, since the bind hides the image's initial home.
Refresh preserves auth files and merges Claude's shared-instruction setting
without replacing unrelated configuration. Rebuilt images update those files
without another login. Removing the home drops the login. Login hosts and files
are pinned in [subscription-auth.md](../subscription-auth.md).
Filename checks catch common mistakes,
not every possible credential; the owner must prepare existing projects.
Image preparation and launch commands are implemented. Host layout migration,
installation, and live gateway operations remain separate operator actions.
