# Set up a coding agent

Breakwater runs Claude Code, Codex, Grok, Muse or Kilo inside Docker OpenShell
(`v0.1.11`) sandboxes.

Run host commands from the Breakwater checkout root in a **Bash terminal**.
These steps target Ubuntu x86-64 with Python 3.11+, Git, UID/GID 1000, and working Docker.
Other hosts need equivalent service configuration. Stop at a failed step.

## Current status

**Codex on Docker is the reference harness; full launcher-level live acceptance on `v0.1.11` remains incomplete.**
An earlier 2026-10-17 live check (prior to the `v0.1.11` upgrade) reused the saved login and reached inference, while shell execution failed with
`bwrap: No permissions to create new namespace`. A follow-up check exposed a lost startup override when `codex exec` received its own `-c` option. Startup
now supplies `--sandbox danger-full-access` unless user arguments select a mode; a regression against the pinned CLI verifies
the resolved permissions without external inference, and model-free shell execution passed on the earlier Docker pin. Live gateway and end-to-end launcher acceptance on `v0.1.11` has not been run yet.

Configuration generation and unit tests pass against a fake gateway script. Claude Code, Grok, Kilo, and Muse are included as documented examples and have not been verified live.

### Codex isolation boundary

Codex startup supplies `--sandbox danger-full-access` when the user has not
selected a sandbox mode. OpenShell provides the container, filesystem and network boundary;
Codex does not create an inner sandbox. This initial choice follows
[OpenAI's container guidance](https://learn.chatgpt.com/docs/agent-approvals-security#run-codex-in-dev-containers).

Rebuild the Codex image to pick up this default. It applies to subscription and
API launches without rewriting the saved home's Codex configuration. An explicit
`--sandbox` option replaces this default and may reproduce the namespace error.
Commands can access the mounted project folder and, in subscription mode, the
saved login inside the container. Use trusted projects; an untrusted command
could read or damage files available within that boundary.

## 1. Generate configuration and install OpenShell

```bash
./setup coding-setup --dest ./out/coding
./setup coding-install
./setup coding-host-check
```

Use a new output directory. Generation writes gateway configurations, provider
profiles, policies and harness home templates without installing services or
storing secrets.

Installation changes host packages and services. It verifies the vendor installer
and pins OpenShell to **v0.1.11**. The installer's upgrade guard stays active.
Native packages or Homebrew are used; Snap cannot pin this release.

## 2. Configure the gateway

Keep its configuration outside the checkout so removing a worktree cannot break
the service. On a fresh Ubuntu installation:

```bash
mkdir -p "$HOME/.config/openshell"
(
  set -eC
  umask 077
  cat ./out/coding/docker.toml > "$HOME/.config/openshell/breakwater-docker.toml"
)
openshell-gateway config preflight --path "$HOME/.config/openshell/breakwater-docker.toml"
systemctl --user edit openshell-gateway
```

The copy refuses an existing file. If one exists, preserve it and compare the
settings before updating it. Preflight must pass.

In the service editor, add this override above the closing comment:

```ini
[Service]
ExecStartPre=
ExecStartPre=/usr/bin/openshell-gateway config preflight --path %h/.config/openshell/breakwater-docker.toml
ExecStartPre=/usr/bin/openshell-gateway generate-certs --output-dir ${OPENSHELL_LOCAL_TLS_DIR} --server-san host.openshell.internal
ExecStart=
ExecStart=/usr/bin/openshell-gateway --config %h/.config/openshell/breakwater-docker.toml
```

These binary paths match the native Ubuntu package. The override selects the
same configuration for preflight and startup, and preserves certificate
generation. Inspect existing overrides first if your service was customized.

Then restart and register the default local mTLS endpoint:

```bash
systemctl --user daemon-reload
systemctl --user restart openshell-gateway
systemctl --user status openshell-gateway
openshell gateway add https://127.0.0.1:17670 --local --name coding
openshell --gateway coding status
openshell --gateway coding gateway info --output json
```

Expect a connected, authenticated gateway at version `0.1.11`, with
`compute_drivers` naming `docker`. If `coding` is already registered, inspect
its endpoint instead of adding it again. A gateway name does not select a driver.
If the service fails, inspect `journalctl --user -u openshell-gateway -n 50 --no-pager`
and resolve the error before continuing.

The generated Docker settings allow project binds and disable resource admission:
this OpenShell pin cannot label raw host binds. Gateway users can request other
binds outside the launcher. Keep access local and restricted to the project owner.
See [ADR 0002](adr/0002-docker-bind-default-vm-supported.md) and its superseding
decision [ADR 0005](adr/0005-docker-only-openshell-public-scope.md).

## 3. Build the chosen harness image

Provide the exact reviewed **Linux amd64** binaries in an artifact directory.
Do not include credentials or host configuration:

```text
artifacts/
  bin/claude, codex, codex-code-mode-host, grok, muse, kilo, rtk
  tree-sitter/*.wasm          # Kilo's matching runtime
```

[The artifact lock](../coding/artifacts.json) checks each input's SHA-256.
Binaries are not included or downloaded by the build command. The lock records a
curated installation; it does not prove vendor signatures or guarantee old
releases remain available. Different binaries need a reviewed lock update.
Only the selected CLI, its helpers and RTK are needed; Kilo also needs its
matching tree-sitter files.

```bash
./setup coding-build --harness codex --artifacts /path/to/artifacts --dest ./out/codex-image
# Replace codex to build another harness. Use a new --dest each time.
```

`coding-image-context` takes the same arguments to prepare files without building.
Builds use an empty Docker auth configuration. The image tags are
`local/breakwater-base:pinned` and `local/breakwater-<harness>:pinned`.
They run as UID/GID **1000**; project files must be writable by that identity.
Rebuild after changing CLI binaries, instructions or skills.

## 4. Choose subscription or API mode

| Launch | Authentication |
| --- | --- |
| Docker Codex, Grok or Claude (default) | Subscription login below; GitHub provider in step 5 |
| Docker with `--api-key`, or Kilo/Muse | Skip login; create harness and GitHub providers in step 5 |

Docker launches of Codex, Grok and Claude use subscriptions by default. Each
harness has its own private home at
`~/.local/state/breakwater/harness-homes/<harness>`, mounted on `/home/sandbox`.
It starts empty. Breakwater never copies or mounts the host's existing harness
login, personal instructions, or credential files. The home must be owned by
UID 1000, matching the images, and lives outside every project folder.

After building the image, run **one** matching login command:

```bash
./setup coding-login --gateway coding --name login-codex --harness codex
./setup coding-login --gateway coding --name login-grok --harness grok
./setup coding-login --gateway coding --name login-claude --harness claude
```

Login attaches no providers and mounts no project. Complete the displayed browser
step on the host; enter device codes only in that login flow.

A saved session is required before the login sandbox is removed. Later project
launches reuse it. A failed login or kept project sandbox reserves the home until
that sandbox is removed. Do not delete its sibling `.lock` file or mount the
home manually to bypass the reservation. See [login recovery](subscription-auth.md#if-a-home-is-already-in-use).

## 5. Create the required providers

API-key launches need the harness provider and GitHub. Subscription project
launches need only GitHub by default; subscription login needs neither. Import
generated profiles, then create only the credentials needed, interactively in
a **Bash** host terminal:

```bash
openshell --gateway coding profile import --from ./out/coding/providers

create_breakwater_provider() (
    set +x
    credential_env=${2:?credential environment variable required}
    read -r -s -p "API key for $1: " api_key </dev/tty || exit 1
    printf '\n' >/dev/tty
    [ -n "$api_key" ] || exit 1
    export "$credential_env=$api_key" || exit 1
    openshell --gateway coding provider create \
        --name "$1" --type "$1" --credential "$credential_env"
)

create_breakwater_provider breakwater-github GH_TOKEN
# API mode only: also create the chosen harness's provider.
# create_breakwater_provider breakwater-codex OPENAI_API_KEY
```

The helper hides input and disables tracing. The key exists temporarily in the
host subshell's environment, then is stored by the gateway. `--credential`
receives the **environment variable name**, such as `GH_TOKEN`, not `api_key`
or the key itself. Keep keys out of shell history, files, images and global exports.

For API mode, call the helper with the chosen harness's provider and variable:

| Provider name/type | Credential environment variable |
| --- | --- |
| `breakwater-claude` | `ANTHROPIC_API_KEY` |
| `breakwater-codex` | `OPENAI_API_KEY` |
| `breakwater-grok` | `XAI_API_KEY` |
| `breakwater-muse` | `META_API_KEY` |
| `breakwater-kilo` | `OPENROUTER_API_KEY` |
| `breakwater-github` | `GH_TOKEN` |

API keys stay at the gateway and are added only to approved service requests;
raw keys must not reach sandbox processes or child shells. Subscription sessions
stay in their dedicated home, separate from API providers.

Git/gh can read GitHub and clone/fetch over HTTPS. Push and API writes have no
allow rule. Other websites, package registries, telemetry, downloads and remote
control need deliberate policy changes. Provider-side tools such as web search
also depend on the service and model.

## 6. Prepare a project and launch

Choose a **new, credential-free project folder** with its own bare clone and
task worktrees. Replace the example URL and project path. This example clones
a public repository. Sandbox names are lowercase DNS labels of at most **19 characters**.

```bash
project="$HOME/workdir/projects/my-project"
repo=https://github.com/owner/repository.git
mkdir -p "$project"
git clone --bare "$repo" "$project/.bare"
git --git-dir "$project/.bare" worktree add -b task "$project/task" HEAD
./setup coding-project-check --project "$project" --worktree "$project/task"
./setup coding-launch --gateway coding --name project-codex --harness codex \
  --project "$project" --worktree "$project/task"
```

Existing scattered worktrees need separate preparation; Breakwater does not migrate
them. Filename-only preflight checks the whole folder, including ignored files,
sibling worktrees and bare-clone filenames, without reading their contents. It
refuses `.env`/`.env.*`, `.netrc`, `.npmrc`, `.pypirc`, `id_rsa`, `id_dsa`,
`id_ecdsa`, `id_ed25519`, `*.pem`, `*.key`, `*.p12`, `*.pfx`. Exactly
`.env.example`, `.env.sample`, `.env.template` are exempt and must contain only
placeholders. Credentials under other names or in Git history remain the owner's
responsibility, including while the project is mounted.

The whole project folder is mounted read-write at the path that Git recorded for
the worktree. That is normally the real path of the project, and `--project` may
then be any link to it. If the recorded path itself goes through a link, for
example after you moved the project and left a link behind, pass exactly that
path: the launcher refuses every other one and names the recorded path. To record
the real path again, run
`git --git-dir "$project/.bare" worktree repair "$project/task"`.

Agents on the same project are **trusted peers**: they can change sibling worktrees and
shared Git metadata. A subscription launch also mounts that harness's dedicated
Breakwater home. Other projects, existing host harness homes, zshrc, `~/.agents`
and `~/.config/gh` are not mounted.

Arguments after `--` go to the CLI; `--image <digest-reference>` selects an
immutable built image. For a repository you trust, Grok may need `-- --trust`;
Muse may need `-- --trust-workspace` to load project rules.

## 7. Finish the session

After the harness exits and you no longer need the sandbox:

```bash
openshell --gateway coding sandbox list --names
openshell --gateway coding sandbox delete project-codex
```

Use your sandbox's exact name. Removal releases the subscription home's
reservation. The saved login and project files remain.

## Use an API key instead

Create the harness provider in step 5 and skip subscription login. For Codex:

```bash
create_breakwater_provider breakwater-codex OPENAI_API_KEY
./setup coding-launch --api-key --gateway coding --name project-codex-api --harness codex \
  --project "$project" --worktree "$project/task"
```

API mode does not mount a subscription home. Kilo and Muse always use API providers.
For Kilo, pass `-- --model openrouter/<model-id>` with your chosen model; its
default selection may use a service outside the allowlist.

The launcher disables automatic provider discovery from host harness homes.
Repeat `--provider NAME` to replace its default providers.

## Image instruction paths

Each image includes [shared instructions](shared-instructions.md) and the
`implement`, `tdd`, `code-review` and `pr` skills. Project rules stay in the
worktree's `AGENTS.md`. Instructions guide behavior; runtime policy enforces
permissions. Check actual discovery in a fresh session.

| Harness | Shared rules in its image home | Baked skills |
| --- | --- | --- |
| Claude Code | `.claude/CLAUDE.md`; image settings also enable project `AGENTS.md` | `.claude/skills` |
| Codex | `.codex/AGENTS.md` | `.agents/skills` |
| Grok | `.grok/AGENTS.md` | `.grok/skills` |
| Muse | `.config/muse/AGENTS.md` | `.config/muse/skills` |
| Kilo | `.config/kilo/AGENTS.md` | `.kilo/skills` |

Subscription startup refreshes image-managed rules and skills from its root-owned
template without replacing login state. See [the login reference](subscription-auth.md)
for preserved files and recovery.

## Verify changes

Run `python3 -m unittest discover -s tests -v` and `bash -n setup`.
After authorized host setup, verify actual startup, shared/project rules and
skills discovery, absent host files/raw keys, provider-backed search/fetch, and all
five harnesses. Local simulations and image builds do not
prove gateway/provider readiness. Record skips and runtime evidence separately.
`BREAKWATER_ARTIFACTS_DIR` enables checksum-pinned image-context checks.
With the local base image available, `BREAKWATER_IMAGE_TESTS=1` additionally builds
separate test-tagged subscription images and exercises startup and image refresh
using synthetic login files, `--network none` and CLI `--version`. It runs no
live subscription login and does not replace the operational image tags.

Adding a CLI: [add-harness.md](add-harness.md). Terms: [GLOSSARY.md](../GLOSSARY.md).
