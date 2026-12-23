"""Docker-only OpenShell coding sandboxes; no host credentials stored."""
from pathlib import Path
from contextlib import contextmanager, nullcontext
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request
from urllib.parse import urlsplit

LIMITS = "Model, spend, and rate limits are outside this boilerplate."
PIN = "2b03ec2d43c574ebe8df85426ddb7ceb98fc50c2"
VERSION = "0.1.11"
TEMPLATES = {".env.example", ".env.sample", ".env.template"}
BLOCKED = {".env", ".netrc", ".npmrc", ".pypirc", "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519"}
INSTALLER_SHA256 = "83d3bdc5ef140ccfa4cdbca02a0777b8754ebf560d44645b626022db975f97d8"
HARNESSES = ("claude", "codex", "grok", "muse", "kilo")
SUBSCRIPTIONS = ("claude", "codex", "grok")
LOGIN_COMMANDS = {"codex": ["login", "--device-auth"], "grok": ["login", "--oauth", "--device-auth"],
                  "claude": ["auth", "login"]}
AUTH_HOSTS = {"codex": ("auth.openai.com",), "grok": ("auth.x.ai", "accounts.x.ai"),
              "claude": ("platform.claude.com", "claude.com", "claude.ai")}
SUBSCRIPTION_INFERENCE = {"codex": "chatgpt.com", "grok": "cli-chat-proxy.grok.com",
                          "claude": "api.anthropic.com"}
AUTH_FILES = {"codex": ".codex/auth.json", "grok": ".grok/auth.json",
              "claude": ".claude/.credentials.json"}
HOSTS = {"claude": "api.anthropic.com", "codex": "api.openai.com", "grok": "api.x.ai",
         "muse": "api.meta.ai", "kilo": "openrouter.ai"}
KEYS = {"claude": "ANTHROPIC_API_KEY", "codex": "OPENAI_API_KEY", "grok": "XAI_API_KEY",
        "muse": "META_API_KEY", "kilo": "OPENROUTER_API_KEY"}
ROOT = Path(__file__).resolve().parents[1]


def build(harness: str, artifacts: Path, dest: Path) -> None:
    image_context(harness, artifacts, dest)
    with tempfile.TemporaryDirectory(prefix="breakwater-docker-") as config:
        for directory, tag in (("base", "local/breakwater-base:pinned"),
                               (harness, f"local/breakwater-{harness}:pinned")):
            subprocess.run(["docker", "--config", config, "build", "--platform", "linux/amd64",
                            "--tag", tag, str(dest / directory)], check=True)


def startup_script(harness: str) -> str:
    options = " --sandbox danger-full-access" if harness == "codex" else ""
    sandbox_choice = '''for argument do
    case "$argument" in
        --) break ;;
        -s|-s?*|--sandbox|--sandbox=*|--approve-for-me|--yolo|--dangerously-bypass-approvals-and-sandbox)
            exec /usr/local/bin/codex "$@" ;;
    esac
done
''' if harness == "codex" else ""
    return f'''#!/bin/sh
set -eu
if [ "${{BREAKWATER_SUBSCRIPTION:-0}}" = "1" ]; then
    unset {KEYS[harness]}
    python3 /opt/breakwater/refresh-home.py /opt/breakwater/home
fi
export GIT_TERMINAL_PROMPT=0
git config --global credential.helper '!f() {{ echo username=x-access-token; echo "password=$GH_TOKEN"; }}; f'
workdir=$1
shift 1
cd -- "$workdir"
{sandbox_choice}exec /usr/local/bin/{harness}{options} "$@"
'''


def write_harness_home(harness: str, selected: Path) -> None:
    selected.mkdir(parents=True, exist_ok=True)
    home = selected / "home"
    rules = {"claude": ".claude/CLAUDE.md", "codex": ".codex/AGENTS.md", "grok": ".grok/AGENTS.md",
             "muse": ".config/muse/AGENTS.md", "kilo": ".config/kilo/AGENTS.md"}[harness]
    target = home / rules
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "docs/shared-instructions.md", target)
    skills = {"claude": ".claude/skills", "codex": ".agents/skills", "grok": ".grok/skills",
              "muse": ".config/muse/skills", "kilo": ".kilo/skills"}[harness]
    shutil.copytree(ROOT / "coding/skills", home / skills)
    if harness == "claude":
        (home / ".claude/settings.json").write_text(json.dumps({"pluginConfigs": {
            "agents-md@builtin": {"options": {"instructionFiles": "claude-md-and-agents-md"}}}}))
    shutil.copyfile(ROOT / "coding/Harness.Dockerfile", selected / "Dockerfile")
    shutil.copyfile(ROOT / "coding/refresh-home.py", selected / "breakwater-refresh-home")
    if harness == "kilo":
        with (selected / "Dockerfile").open("a") as stream:
            stream.write('COPY tree-sitter/ /opt/kilo/tree-sitter/\nENV KILO_TREE_SITTER_WASM_DIR=/opt/kilo/tree-sitter\n')
    (selected / "breakwater-start").write_text(startup_script(harness))


def image_context(harness: str, artifacts: Path, dest: Path) -> None:
    checks = json.loads((ROOT / "coding/artifacts.json").read_text())["sha256"]
    names = [harness] + (["codex-code-mode-host"] if harness == "codex" else []) + ["rtk"]
    sources = [(artifacts / "bin" / name, checks[name]) for name in names]
    if harness == "kilo":
        sources += [(artifacts / "tree-sitter" / name, checksum)
                    for name, checksum in checks["tree-sitter"].items()]
    for source, expected in sources:
        if source.is_symlink():
            raise ValueError(f"use a regular pinned artifact, not a symlink: {source.name}")
        with source.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        if checksum != expected:
            raise ValueError(f"artifact checksum mismatch: {source.name}")
    dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    base = dest / "base"
    base.mkdir()
    shutil.copyfile(ROOT / "coding/Base.Dockerfile", base / "Dockerfile")
    shutil.copyfile(artifacts / "bin/rtk", base / "rtk")
    selected = dest / harness
    (selected / "bin").mkdir(parents=True)
    for name in names[:-1]:
        shutil.copyfile(artifacts / "bin" / name, selected / "bin" / name)
    write_harness_home(harness, selected)
    if harness == "kilo":
        shutil.copytree(artifacts / "tree-sitter", selected / "tree-sitter",
                        ignore=lambda directory, names: [name for name in names if name not in checks["tree-sitter"]])


def policy(harness: str, *, subscription: bool = False, login: bool = False) -> dict:
    rules: dict = {
        "version": 1,
        "filesystem_policy": {"include_workdir": True,
                              "read_only": ["/usr", "/lib", "/lib64", "/etc", "/proc", "/dev/urandom", "/opt/breakwater"]
                                           + (["/opt/kilo"] if harness == "kilo" else []),
                              "read_write": ["/tmp", "/dev/null", "/home/sandbox", "/workspace"]},
        "landlock": {"compatibility": "hard_requirement"},
        "process": {"run_as_user": "1000", "run_as_group": "1000"},
        "network_policies": {
            "inference": {"endpoints": [{"host": HOSTS[harness], "port": 443, "protocol": "rest",
                                         "access": "read-write", "enforcement": "enforce"}],
                          "binaries": [{"path": f"/usr/local/bin/{harness}"}]},
            "github": {"endpoints": [
                {"host": "api.github.com", "port": 443, "protocol": "rest",
                 "access": "read-only", "enforcement": "enforce"},
                {"host": "api.github.com", "port": 443, "path": "/graphql", "protocol": "graphql",
                 "access": "read-only", "enforcement": "enforce"},
                {"host": "github.com", "port": 443, "protocol": "rest", "enforcement": "enforce",
                 "rules": [{"allow": {"method": "GET", "path": "**"}},
                           {"allow": {"method": "HEAD", "path": "**"}},
                           {"allow": {"method": "OPTIONS", "path": "**"}},
                           {"allow": {"method": "POST", "path": "/**/git-upload-pack"}}]}],
                       "binaries": [{"path": "/usr/bin/git"}, {"path": "/usr/bin/gh"},
                                    {"path": "/usr/lib/git-core/git-remote-https"}]},
        },
    }
    if subscription:
        network = rules["network_policies"]
        network["inference"]["endpoints"][0]["host"] = SUBSCRIPTION_INFERENCE[harness]
        if harness == "codex":
            # Codex subscriptions use HTTP and WebSocket on the same host.
            network["inference"]["endpoints"] = [{"host": "chatgpt.com", "port": 443}]
        network["authentication"] = {
            "endpoints": [{"host": host, "port": 443, "protocol": "rest", "access": "read-write",
                           "enforcement": "enforce"} for host in AUTH_HOSTS[harness]],
            "binaries": [{"path": f"/usr/local/bin/{harness}"}],
        }
    if login:
        del rules["network_policies"]["github"]
    return rules


def recorded_project(worktree: Path) -> Path:
    text = (worktree / ".git").read_text(encoding="utf-8")
    if not text.startswith("gitdir:"):
        raise ValueError("task worktree gitdir is not recorded")
    gitdir = Path(text.split(":", 1)[1].strip())
    if ".bare" not in gitdir.parts:
        raise ValueError("task worktree must belong to the project's .bare clone")
    return Path(*gitdir.parts[:gitdir.parts.index(".bare")])


@contextmanager
def subscription_slot(home: Path, gateway: str, name: str):
    import fcntl
    if home.resolve() != home:
        raise ValueError("subscription home must not contain symlinks")
    home.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    home.parent.chmod(0o700)
    home.mkdir(mode=0o700, exist_ok=True)
    if home.stat().st_uid != 1000:
        raise ValueError("subscription home must be owned by image UID 1000")
    home.chmod(0o700)
    state = home.with_suffix(".lock")
    with os.fdopen(os.open(state, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600), "r+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("subscription home is in use by another launch") from None
        recorded = lock.read().strip()
        if recorded:
            owner = json.loads(recorded)
            page = ""
            while True:
                result = json.loads(subprocess.check_output([
                    "openshell", "--gateway", owner["gateway"], "--workspace", owner["workspace"],
                    "sandbox", "list", "--output", "json", "--page-token", page], text=True))
                if not isinstance(result.get("sandboxes"), list):
                    raise ValueError("cannot verify the subscription home reservation")
                if any(sandbox["name"] == owner["name"] for sandbox in result["sandboxes"]):
                    raise ValueError(f"subscription home is in use: remove sandbox {owner['name']} "
                                     f"on gateway {owner['gateway']} in workspace {owner['workspace']}")
                page = result.get("next_page_token", "")
                if not page:
                    break
        lock.seek(0)
        lock.truncate()
        json.dump({"gateway": gateway, "workspace": os.environ.get("OPENSHELL_WORKSPACE", "default"),
                   "name": name}, lock)
        lock.flush()
        os.fsync(lock.fileno())
        yield lock.fileno()


def launch(harness: str, name: str, gateway: str,
           project: Path | None, worktree: Path | None,
           image: str, providers: list[str], arguments: list[str], *, api_key: bool = False,
           login: bool = False) -> None:
    if "OPENSHELL_GATEWAY_ENDPOINT" in os.environ:
        raise ValueError("coding launch uses named gateways; unset OPENSHELL_GATEWAY_ENDPOINT")
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,17}[a-z0-9])?", name):
        raise ValueError("sandbox name must be a DNS label of at most 19 characters")
    command = ["openshell", "--gateway", gateway, "sandbox", "create", "--name", name,
               "--from", image, "--no-auto-providers", "--env", "HOME=/home/sandbox"]
    subscription = harness in SUBSCRIPTIONS and not api_key
    if login and not subscription:
        raise ValueError("subscription login requires Claude, Codex, or Grok")
    if not login and (project is None or worktree is None):
        raise ValueError("Docker requires --project and --worktree")
    mounted: dict = {"docker": {"mounts": []}}
    destination = "/workspace"
    recorded = None
    if not login:
        assert project is not None and worktree is not None
        resolved = project.resolve(strict=True)
        relative = project_check(resolved, worktree)
        recorded = recorded_project(resolved / relative)
        if recorded.resolve() != resolved or recorded not in (resolved, Path(os.path.abspath(project))):
            raise ValueError(f"recorded project path {recorded} must be --project "
                             "or the checked project it resolves to")
        # Git worktrees can store absolute links to the bare clone; retain those paths in the sandbox.
        mounted["docker"]["mounts"].append({"type": "bind", "source": str(resolved),
                                           "target": str(recorded), "read_only": False})
        destination = str(recorded / relative)
    if subscription:
        home = Path.home() / ".local/state/breakwater/harness-homes" / harness
        mounted["docker"]["mounts"].append({"type": "bind", "source": str(home),
                                           "target": "/home/sandbox", "read_only": False})
        command += ["--env", "BREAKWATER_SUBSCRIPTION=1"]
    command += ["--driver-config-json", json.dumps(mounted)]
    version = subprocess.check_output(["openshell", "--version"], text=True).strip()
    if version != f"openshell {VERSION}":
        raise ValueError(f"openshell v{VERSION} required; found {version}")
    info = json.loads(subprocess.check_output(
        ["openshell", "--gateway", gateway, "gateway", "info", "--output", "json"], text=True))
    if (info.get("version") != VERSION
            or [driver.get("name") for driver in info.get("compute_drivers", [])] != ["docker"]):
        raise ValueError(f"gateway must run OpenShell v{VERSION} with the docker driver")
    if urlsplit(info.get("server", "")).hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("coding launch requires a local gateway; host paths cannot be checked remotely")
    defaults = [] if login else (["breakwater-github"] if subscription else [f"breakwater-{harness}", "breakwater-github"])
    for provider in providers or defaults:
        command += ["--provider", provider]
    if login:
        command += ["--tty"]
    slot = subscription_slot(home, gateway, name) if subscription else nullcontext()
    with slot as subscription_lock, tempfile.TemporaryDirectory(prefix="breakwater-policy-") as temporary:
        if subscription and not login:
            auth = home / AUTH_FILES[harness]
            if auth.is_symlink() or auth.parent.is_symlink() or not auth.is_file():
                raise ValueError(f"run coding-login --gateway {gateway} --harness {harness} "
                                 f"--name login-{harness} before a subscription project launch")
        path = Path(temporary) / "policy.yaml"
        rules = policy(harness, subscription=subscription, login=login)
        if recorded is not None:
            rules["filesystem_policy"]["read_write"].append(str(recorded))
        path.write_text(json.dumps(rules, indent=2))
        command += ["--policy", str(path), "--", "/usr/local/bin/breakwater-start", destination]
        # Keep the home locked if the launcher dies while OpenShell is still creating it.
        held = () if subscription_lock is None else (subscription_lock,)
        subprocess.run(command + arguments, check=True, pass_fds=held)
        if login:
            auth = home / AUTH_FILES[harness]
            if auth.is_symlink() or auth.parent.is_symlink() or not auth.is_file():
                raise ValueError(f"no saved subscription session after login; sandbox {name} retained")
            subprocess.run(["openshell", "--gateway", gateway, "sandbox", "delete", name],
                           check=True, pass_fds=held)


def host_check() -> None:
    for binary in ("openshell", "openshell-gateway"):
        version = subprocess.check_output([binary, "--version"], text=True).strip()
        if version != f"{binary} {VERSION}":
            raise ValueError(f"{binary} v{VERSION} required; found {version}")
    with tempfile.TemporaryDirectory(prefix="breakwater-docker-") as config:
        subprocess.run(["docker", "--config", config, "version"], check=True)


def install() -> None:
    url = f"https://raw.githubusercontent.com/ai-openshell/openshell/{PIN}/install.sh"
    with urllib.request.urlopen(url, timeout=30) as response:
        script = response.read()
    if hashlib.sha256(script).hexdigest() != INSTALLER_SHA256:
        raise ValueError("pinned OpenShell installer checksum mismatch")
    with tempfile.TemporaryDirectory(prefix="breakwater-install-") as temporary:
        path = Path(temporary) / "install.sh"
        path.write_bytes(script)
        # Snap cannot pin a release; let the installer select Debian/RPM or Homebrew.
        environment = {key: value for key, value in os.environ.items()
                       if key not in {"OPENSHELL_INSTALL_METHOD", "OPENSHELL_ACK_BREAKING_UPGRADE"}}
        environment["OPENSHELL_VERSION"] = f"v{VERSION}"
        subprocess.run(["sh", str(path)], env=environment, check=True)


def project_check(project: Path, worktree: Path) -> Path:
    project = project.resolve(strict=True)
    worktree = worktree.resolve(strict=True)
    if Path.home().resolve().is_relative_to(project):
        raise ValueError("project mount cannot include the host home")
    homes = Path.home() / ".local/state/breakwater/harness-homes"
    for harness in SUBSCRIPTIONS:
        home = (homes / harness).resolve()
        if home.is_relative_to(project) or project.is_relative_to(home):
            raise ValueError("project mount cannot overlap a subscription home")
    bare = project / ".bare"
    if not bare.is_dir() or bare.is_symlink():
        raise ValueError("project must contain its own .bare clone")
    if worktree == project or not worktree.is_relative_to(project):
        raise ValueError("task worktree must be inside the unique project folder")
    common = Path(subprocess.check_output(
        ["git", "-C", str(worktree), "rev-parse", "--path-format=absolute", "--git-common-dir"],
        text=True).strip()).resolve(strict=True)
    if common != bare:
        raise ValueError("task worktree must belong to the project's .bare clone")

    def unreadable(error: OSError) -> None:
        raise error

    for directory, dirs, files in os.walk(project, onerror=unreadable, followlinks=False):
        for name in files + [name for name in dirs if (Path(directory) / name).is_symlink()]:
            if name not in TEMPLATES and (name in BLOCKED or name.startswith(".env.")
                                         or name.endswith((".pem", ".key", ".p12", ".pfx"))):
                relative = (Path(directory) / name).relative_to(project)
                raise ValueError(f"credential filename: {relative}; move it outside the project")
    return worktree.relative_to(project)


def setup(dest: Path) -> None:
    dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    text = f'''# OpenShell v{VERSION}, commit {PIN}
# {LIMITS}
# Providers are created interactively in a host terminal, never in this file.
[openshell]
version = 2

[openshell.gateway]
compute_driver = "docker"

[openshell.drivers.docker]
default_image = "nvcr.io/nvidia/base/ubuntu:24.04"
allow_driver_config = true
enable_bind_mounts = true
image_pull_policy = "if_not_present"
sandbox_runtime_image = "quay.io/ai-openshell/sandbox:{VERSION}"
supervisor_image = "quay.io/ai-openshell/supervisor:{VERSION}"
# v{VERSION} cannot label/admit raw host binds; explicit coding isolation trade.
[openshell.drivers.docker.resource_admission]
enabled = false
'''
    (dest / "docker.toml").write_text(text)
    (dest / "providers").mkdir()
    (dest / "policies").mkdir()
    for harness in HARNESSES + ("github",):
        if harness != "github":
            write_harness_home(harness, dest / "harness-homes" / harness)
        rules = policy("codex" if harness == "github" else harness)
        network = rules["network_policies"]["github" if harness == "github" else "inference"]
        profile = {
            "id": f"breakwater-{harness}", "display_name": f"Breakwater {harness}",
            "description": f"Pinned Breakwater {harness} image endpoints",
            "category": "source_control" if harness == "github" else "inference",
            "credentials": [{"name": "api_key", "description": "Gateway-held API credential",
                             "env_vars": ["GH_TOKEN"] if harness == "github" else [KEYS[harness]],
                             "required": True, "auth_style": "header" if harness == "claude" else "bearer",
                             "header_name": "x-api-key" if harness == "claude" else "authorization"}],
            "discovery": {"credentials": ["api_key"]}, "endpoints": network["endpoints"],
            "binaries": [binary["path"] for binary in network["binaries"]],
        }
        if harness != "github":
            profile["inference_capable"] = True
            (dest / "policies" / f"{harness}.yaml").write_text(json.dumps(rules, indent=2) + "\n")
            if harness in SUBSCRIPTIONS:
                (dest / "policies" / f"{harness}-subscription.yaml").write_text(
                    json.dumps(policy(harness, subscription=True), indent=2) + "\n")
        (dest / "providers" / f"breakwater-{harness}.yaml").write_text(json.dumps(profile, indent=2) + "\n")
