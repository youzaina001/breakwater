# Breakwater

Breakwater generates host gateway configuration, network/filesystem policies, provider profiles, and custom Docker harness images for running coding-agent CLIs inside [OpenShell](https://github.com/ai-openshell/openshell) (`v0.1.11`) sandboxes without mounting host credentials.

It exists as a reproducible personal reference setup so a coding-agent session can edit one project folder and reach approved model endpoints without inheriting host dotfiles, shell profiles, or unrelated repositories.

## Prerequisites and personal setup assumptions

This repository captures the author's Ubuntu x86-64 workstation setup rather than a zero-configuration installer:

- **Host environment:** Ubuntu x86-64 with Git, Bash, **Python 3.11+** (no external Python packages), working Docker Engine, and local user UID/GID **1000** (matching the sandbox container user).
- **Upstream OpenShell pin:** OpenShell **v0.1.11** (`2b03ec2d`) installed via the SHA-256-verified upstream script from `ai-openshell/openshell`.
- **Project layout:** Each mounted project must live in its own dedicated directory containing a `.bare` clone and task worktrees inside that directory.
- **Manual binary staging:** Harness CLIs and `rtk` are not bundled. You must obtain and stage the checksum-pinned **Linux amd64** binaries (and Kilo tree-sitter `.wasm` files if building Kilo) matching [coding/artifacts.json](coding/artifacts.json).

## Try it (configuration generation)

Print available subcommands without installing host services or writing files:

```bash
./setup
```

Generate a self-contained Docker gateway configuration, provider profiles, policy files, and harness build templates into a new output directory without touching host services or storing secrets:

```bash
./setup coding-setup --dest ./out/coding
```

Follow the [coding guide](docs/sandboxed-agents.md) from step 1 to install OpenShell, configure the user `openshell-gateway` service, stage binaries, build images, and launch a sandbox.

For an offline interactive walkthrough of the Docker containment topology, authentication modes, six-stage launch flow, and refusal checks, open [docs/visualizations/index.html](docs/visualizations/index.html) locally in a browser.

## Threat model and boundaries

Breakwater relies on OpenShell `v0.1.11` for containment and carries deliberate tradeoffs you should understand before using it:

- **Docker bind mounts:** `docker.toml` enables `enable_bind_mounts = true` and sets `resource_admission.enabled = false` because OpenShell `v0.1.11` cannot label raw host bind mounts. Anyone with access to the local `openshell-gateway` socket could request other bind mounts outside this launcher.
- **Shared project trust boundary:** The entire unique project folder (all sibling worktrees and `.bare` Git metadata) is bind-mounted read-write. Agents working concurrently on the same project can read or modify each other's worktrees and repository metadata.
- **Subscription home access:** Docker subscription launches (`codex`, `grok`, `claude`) mount `~/.local/state/breakwater/harness-homes/<harness>` read-write onto `/home/sandbox`. Any code executed inside the sandbox can read or modify that harness's saved OAuth session files.
- **Codex inner sandbox disabled by default:** `breakwater-start` starts Codex with `--sandbox danger-full-access` unless you pass an explicit sandbox flag, because hardened OpenShell `v0.1.11` Docker containers block nested `bubblewrap` namespaces. OpenShell is the sole container, filesystem, and network isolation layer.
- **Filename-only credential preflight:** `coding-project-check` and `coding-launch` block common credential filenames (`.env`, `.env.*` except exact templates, `.netrc`, `.npmrc`, `.pypirc`, `id_*`, `*.pem`, `*.key`, `*.p12`, `*.pfx`) across the project folder without reading file contents. Secrets under other filenames or in Git history remain your responsibility.
- **Gateway-held API keys and read-only GitHub policy:** Gateway providers hold API keys and `GH_TOKEN`; raw keys are not baked into images or written into `docker.toml`. The generated GitHub network policy permits read-only REST/GraphQL and Git clone/fetch (`GET`, `HEAD`, `OPTIONS`, `POST /**/git-upload-pack`) with no push or write allow rule, subject to OpenShell `v0.1.11` enforcement.

## Current status

- **Codex on Docker (reference harness):** OpenShell `v0.1.11` configuration generation, launcher/policy simulation tests, and artifact-pinned Codex permission checks pass, and model-free shell execution passed on the earlier pin. An earlier recorded live Codex task passed on 2026-10-17, while full launcher-level live acceptance on `v0.1.11` remains incomplete. See [coding status](docs/sandboxed-agents.md#current-status) before running it live.
- **Claude Code, Grok, Kilo, and Muse:** Included as documented examples matching the pinned artifact lock and policies; none of these harnesses has been verified in live runs.

## Maintenance and non-affiliation

Breakwater is a personal reference setup maintained on a best-effort basis with no support SLA. GitHub Issues are open for bug reports.

Breakwater is an independent personal project and is not affiliated with or endorsed by NVIDIA, the OpenShell maintainers, CNCF, Anthropic, OpenAI, xAI, Meta, Kilo, or Canonical. OpenShell (`ai-openshell/openshell`) is licensed separately under Apache-2.0. Breakwater ships no coding-agent binaries, models, or OpenShell packages.

## Development checks

```bash
python3 -m unittest discover -s tests -v
bash -n setup
mypy boilerplate
```

Run the suite as a regular user with UID/GID **1000** (matching the container user). Tests covering Docker image builds (`BREAKWATER_IMAGE_TESTS`) and artifact staging (`BREAKWATER_ARTIFACTS_DIR`) skip unless those variables are set. The default test suite exercises configuration generation and launcher logic against a fake `openshell` script; green tests do not prove a live OpenShell gateway or provider works.

[Architecture visual](docs/visualizations/index.html) ·
[Coding guide](docs/sandboxed-agents.md) ·
[Subscription login reference](docs/subscription-auth.md) ·
[Add a harness](docs/add-harness.md) ·
[Glossary](GLOSSARY.md) ·
[Design decisions](docs/adr/0001-openshell-isolates-coding-agents.md) ·
[Security policy](SECURITY.md)
