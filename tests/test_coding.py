"""Docker OpenShell coding bootstrap tests."""
from pathlib import Path
import contextlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import time
import tomllib
import unittest
from unittest.mock import patch

from boilerplate.cli import main

ROOT = Path(__file__).resolve().parents[1]


class CodingSetup(unittest.TestCase):
    def test_setup_writes_docker_profile_without_credentials(self):
        with tempfile.TemporaryDirectory() as temporary:
            dest = Path(temporary) / "coding"
            result = subprocess.run([str(ROOT / "setup"), "coding-setup", "--dest", str(dest)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            docker = tomllib.loads((dest / "docker.toml").read_text())["openshell"]
            self.assertEqual(docker["version"], 2)
            self.assertEqual(docker["gateway"]["compute_driver"], "docker")
            self.assertTrue(docker["drivers"]["docker"]["enable_bind_mounts"])
            self.assertTrue(docker["drivers"]["docker"]["allow_driver_config"])
            self.assertFalse(docker["drivers"]["docker"]["resource_admission"]["enabled"])
            self.assertNotIn("credentials", docker)
            self.assertEqual(docker["drivers"]["docker"]["default_image"], "nvcr.io/nvidia/base/ubuntu:24.04")
            self.assertEqual(
                docker["drivers"]["docker"]["sandbox_runtime_image"],
                "quay.io/ai-openshell/sandbox:0.1.11",
            )
            self.assertEqual(
                docker["drivers"]["docker"]["supervisor_image"],
                "quay.io/ai-openshell/supervisor:0.1.11",
            )
            self.assertFalse((dest / "vm.toml").exists())
            self.assertFalse((dest / "domain.xml").exists())
            self.assertIn("v0.1.11", result.stdout)

    def test_setup_supplies_five_inference_profiles_and_read_only_github(self):
        with tempfile.TemporaryDirectory() as temporary:
            dest = Path(temporary) / "coding"
            result = subprocess.run([str(ROOT / "setup"), "coding-setup", "--dest", str(dest)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            for harness, host, variable in (("claude", "api.anthropic.com", "ANTHROPIC_API_KEY"),
                                             ("codex", "api.openai.com", "OPENAI_API_KEY"),
                                             ("grok", "api.x.ai", "XAI_API_KEY"),
                                             ("muse", "api.meta.ai", "META_API_KEY"),
                                             ("kilo", "openrouter.ai", "OPENROUTER_API_KEY")):
                with self.subTest(harness=harness):
                    provider = json.loads((dest / "providers" / f"breakwater-{harness}.yaml").read_text())
                    self.assertEqual(provider["credentials"][0]["env_vars"], [variable])
                    self.assertNotIn("value", provider["credentials"][0])
                    self.assertEqual(provider["binaries"], [f"/usr/local/bin/{harness}"])
                    self.assertEqual(provider["endpoints"][0]["host"], host)
                    policy = json.loads((dest / "policies" / f"{harness}.yaml").read_text())
                    self.assertEqual(policy["network_policies"]["inference"]["binaries"],
                                     [{"path": f"/usr/local/bin/{harness}"}])
                    if harness == "kilo":
                        self.assertIn("/opt/kilo", policy["filesystem_policy"]["read_only"])
            github = json.loads((dest / "providers/breakwater-github.yaml").read_text())
            self.assertEqual(github["endpoints"][0]["access"], "read-only")
            github_com = next(item for item in github["endpoints"] if item["host"] == "github.com")
            self.assertEqual(github_com["rules"][-1],
                             {"allow": {"method": "POST", "path": "/**/git-upload-pack"}})

    def test_github_read_allows_graphql_and_fetch_without_push(self):
        with tempfile.TemporaryDirectory() as temporary:
            dest = Path(temporary) / "coding"
            result = subprocess.run([str(ROOT / "setup"), "coding-setup", "--dest", str(dest)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            graphql = {"host": "api.github.com", "port": 443, "path": "/graphql",
                       "protocol": "graphql", "access": "read-only", "enforcement": "enforce"}
            fetch_rules = [{"allow": {"method": "GET", "path": "**"}},
                           {"allow": {"method": "HEAD", "path": "**"}},
                           {"allow": {"method": "OPTIONS", "path": "**"}},
                           {"allow": {"method": "POST", "path": "/**/git-upload-pack"}}]
            provider = json.loads((dest / "providers/breakwater-github.yaml").read_text())
            self.assertIn(graphql, provider["endpoints"])
            github_com = next(item for item in provider["endpoints"] if item["host"] == "github.com")
            self.assertEqual(github_com["rules"], fetch_rules)
            self.assertNotIn("git-receive-pack", (dest / "providers/breakwater-github.yaml").read_text())
            for harness in ("claude", "codex", "grok", "muse", "kilo"):
                text = (dest / "policies" / f"{harness}.yaml").read_text()
                policy = json.loads(text)
                endpoints = policy["network_policies"]["github"]["endpoints"]
                self.assertIn(graphql, endpoints)
                rules = next(item for item in endpoints if item["host"] == "github.com")["rules"]
                self.assertEqual(rules, fetch_rules)
                self.assertNotIn("git-receive-pack", text)

    def test_startup_clone_sends_placeholder_github_token(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            dest = root / "coding"
            result = subprocess.run([str(ROOT / "setup"), "coding-setup", "--dest", str(dest)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            script = dest / "harness-homes" / "kilo" / "breakwater-start"
            text = script.read_text()
            self.assertIn("username=x-access-token", text)
            self.assertIn("password=$GH_TOKEN", text)
            self.assertIn("GIT_TERMINAL_PROMPT=0", text)
            placeholder = "openshell-placeholder"
            self.assertNotIn(placeholder, text)
            home = root / "sandbox-home"
            workdir = root / "work"
            home.mkdir()
            workdir.mkdir()
            env = {key: value for key, value in os.environ.items()
                   if not key.startswith("GIT_CONFIG") and key != "GH_TOKEN"}
            env["HOME"] = str(home)
            env["GH_TOKEN"] = placeholder
            env["GIT_TERMINAL_PROMPT"] = "0"
            subprocess.run(["sh", str(script), str(workdir)], env=env, capture_output=True, text=True)
            config = (home / ".gitconfig").read_text()
            self.assertIn("password=$GH_TOKEN", config)
            self.assertNotIn(placeholder, config)
            filled = subprocess.run(["git", "credential", "fill"],
                                    input="protocol=https\nhost=github.com\n\n",
                                    env=env, capture_output=True, text=True)
            self.assertEqual(filled.returncode, 0, filled.stderr)
            self.assertNotIn("-c", filled.args)
            self.assertIn("username=x-access-token", filled.stdout)
            self.assertIn(f"password={placeholder}", filled.stdout)

    def test_generated_startup_uses_openshell_isolation_for_codex(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            dest = root / "coding"
            result = subprocess.run([str(ROOT / "setup"), "coding-setup", "--dest", str(dest)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            home = root / "home"
            home.mkdir()
            stub = root / "harness"
            stub.write_text("#!/usr/bin/python3\nimport json, sys\nprint(json.dumps(sys.argv[1:]))\n")
            stub.chmod(0o755)
            arguments = ["exec", "--json", "-c", 'approval_policy="never"', "a prompt with spaces"]
            for harness in ("codex", "claude", "grok", "muse", "kilo"):
                with self.subTest(harness=harness):
                    script = (dest / "harness-homes" / harness / "breakwater-start").read_text()
                    script = script.replace(f"/usr/local/bin/{harness}", str(stub))
                    result = subprocess.run(["sh", "-s", "--", str(root), *arguments],
                        input=script, env={"HOME": str(home), "PATH": os.environ["PATH"]},
                        capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    expected = (["--sandbox", "danger-full-access"]
                                if harness == "codex" else []) + arguments
                    self.assertEqual(json.loads(result.stdout), expected)

    def test_kilo_home_bakes_skills_under_dot_kilo(self):
        with tempfile.TemporaryDirectory() as temporary:
            dest = Path(temporary) / "coding"
            result = subprocess.run([str(ROOT / "setup"), "coding-setup", "--dest", str(dest)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            home = dest / "harness-homes" / "kilo" / "home"
            self.assertEqual((home / ".config/kilo/AGENTS.md").read_text(),
                             (ROOT / "docs/shared-instructions.md").read_text())
            self.assertEqual({path.name for path in (home / ".kilo/skills").iterdir()},
                             {"implement", "tdd", "code-review", "pr"})
            self.assertFalse((home / ".config/kilo/skills").exists())
            row = next(line for line in (ROOT / "docs/sandboxed-agents.md").read_text().splitlines()
                       if line.startswith("| Kilo |"))
            self.assertIn("`.kilo/skills`", row)
            self.assertNotIn(".config/kilo/skills", row)

    def test_generated_subscription_refresh_updates_rules_and_skills_without_changing_login(self):
        for harness, rules, skills, auth in (
                ("codex", ".codex/AGENTS.md", ".agents/skills", [".codex/auth.json"]),
                ("grok", ".grok/AGENTS.md", ".grok/skills", [".grok/auth.json", ".grok/auth.json.lock", ".grok/mcp_credentials.json"]),
                ("claude", ".claude/CLAUDE.md", ".claude/skills", [".claude/.credentials.json", ".claude.json"])):
            with self.subTest(harness=harness), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                dest = root / "coding"
                result = subprocess.run([str(ROOT / "setup"), "coding-setup", "--dest", str(dest)],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                image = dest / "harness-homes" / harness
                home = root / "saved-home"
                (home / rules).parent.mkdir(parents=True)
                (home / rules).write_text("stale instructions")
                (home / skills / "implement").mkdir(parents=True)
                (home / skills / "implement/SKILL.md").write_text("stale skill")
                for relative in auth:
                    (home / relative).parent.mkdir(parents=True, exist_ok=True)
                    (home / relative).write_text("synthetic login fixture")
                if harness == "claude":
                    (home / ".claude/settings.json").write_text(json.dumps({"theme": "dark",
                        "pluginConfigs": {"custom": {"enabled": True}}}))
                result = subprocess.run(["python3", str(image / "breakwater-refresh-home"), str(image / "home")],
                                        env={**os.environ, "HOME": str(home)}, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((home / rules).read_text(), (ROOT / "docs/shared-instructions.md").read_text())
                self.assertEqual((home / skills / "implement/SKILL.md").read_text(),
                                 (ROOT / "coding/skills/implement/SKILL.md").read_text())
                for relative in auth:
                    self.assertEqual((home / relative).read_text(), "synthetic login fixture")
                if harness == "claude":
                    settings = json.loads((home / ".claude/settings.json").read_text())
                    self.assertEqual(settings["theme"], "dark")
                    self.assertEqual(settings["pluginConfigs"]["custom"], {"enabled": True})
                    self.assertEqual(settings["pluginConfigs"]["agents-md@builtin"]["options"]["instructionFiles"],
                                     "claude-md-and-agents-md")

    def test_install_refuses_changed_pinned_installer_before_execution(self):
        with patch("urllib.request.urlopen", return_value=io.BytesIO(b"changed installer")), \
                patch("subprocess.run") as run, contextlib.redirect_stderr(io.StringIO()) as error:
            with self.assertRaises(SystemExit) as stopped:
                main(["coding-install"])
            self.assertEqual(stopped.exception.code, 1)
            self.assertIn("checksum", error.getvalue())
            run.assert_not_called()

    def test_image_context_refuses_an_unpinned_harness_artifact(self):
        with tempfile.TemporaryDirectory() as temporary:
            artifacts = Path(temporary) / "artifacts"
            (artifacts / "bin").mkdir(parents=True)
            (artifacts / "bin" / "codex").write_bytes(b"unreviewed CLI")
            for command in ("coding-image-context", "coding-build"):
                with self.subTest(command=command):
                    result = subprocess.run([str(ROOT / "setup"), command, "--harness", "codex",
                                             "--artifacts", str(artifacts), "--dest", str(Path(temporary) / "image")],
                                            capture_output=True, text=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("checksum", result.stderr)

    def test_no_argument_setup_prints_cli_help_and_exits_zero(self):
        result = subprocess.run([str(ROOT / "setup")], stdin=subprocess.DEVNULL,
                                start_new_session=True, timeout=5, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("coding-setup", result.stdout)
        self.assertIn("coding-launch", result.stdout)

    def test_removed_guest_commands_and_vm_flags_are_refused(self):
        removed = (
            ["check", "--hash", "x", "--dest", "/tmp/unused"],
            ["prepare", "--image", "/tmp/a", "--config", "/tmp/b", "--dest", "/tmp/c"],
            ["host-check"],
            ["launch", "--dest", "/tmp/unused"],
            ["coding-host-check", "--profile", "docker"],
            ["coding-login", "--profile", "docker", "--harness", "codex", "--name", "l", "--gateway", "g"],
            ["coding-launch", "--profile", "vm", "--harness", "codex", "--name", "t", "--gateway", "g"],
            ["coding-launch", "--harness", "codex", "--name", "t", "--gateway", "g",
             "--repo", "https://github.com/owner/repo.git"],
        )
        for argv in removed:
            with self.subTest(argv=argv), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as stopped:
                    main(argv)
                self.assertEqual(stopped.exception.code, 2)


class CodingProject(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.project = Path(self.temporary.name).resolve() / "project"
        self.project.mkdir()
        self.worktree = self.project / "task"
        subprocess.run(["git", "init", "--bare", str(self.project / ".bare")],
                       check=True, capture_output=True)
        git = ["git", "--git-dir", str(self.project / ".bare")]
        tree = subprocess.check_output(git + ["hash-object", "-w", "-t", "tree", "--stdin"],
                                       input="", text=True).strip()
        commit = subprocess.check_output(git + ["-c", "user.name=Fixture", "-c",
                                                "user.email=fixture@example.test", "commit-tree",
                                                tree, "-m", "synthetic fixture"], text=True).strip()
        subprocess.run(git + ["worktree", "add", "-b", "task", str(self.worktree), commit],
                       check=True, capture_output=True)

    def check(self):
        return subprocess.run([str(ROOT / "setup"), "coding-project-check", "--project",
                               str(self.project), "--worktree", str(self.worktree)],
                              capture_output=True, text=True)

    def test_ignored_credential_filename_in_sibling_blocks_project(self):
        sibling = self.project / "other-task"
        sibling.mkdir()
        (sibling / ".env.production").touch(mode=0)
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("credential filename", result.stderr)
        self.assertIn("other-task/.env.production", result.stderr)

    def test_exact_templates_are_allowed_and_every_fixed_blocked_name_is_refused(self):
        for name in (".env.example", ".env.sample", ".env.template"):
            (self.worktree / name).touch(mode=0)
        self.assertEqual(self.check().returncode, 0)
        for name in (".env", ".env.local", ".env.example.local", ".ENV.key", ".netrc", ".npmrc",
                     ".pypirc", "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519",
                     "cert.pem", "token.key", "bundle.p12", "bundle.pfx"):
            with self.subTest(name=name):
                path = self.worktree / name
                path.touch(mode=0)
                result = self.check()
                path.unlink()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("credential filename", result.stderr)

    def test_worktree_attached_to_external_git_metadata_is_refused(self):
        result = subprocess.run([str(ROOT / "setup"), "coding-project-check", "--project",
                                 str(self.project), "--worktree", str(ROOT)],
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("inside", result.stderr)

    def test_project_cannot_be_the_host_home_even_with_valid_bare_layout(self):
        with patch("pathlib.Path.home", return_value=self.project), \
                contextlib.redirect_stderr(io.StringIO()) as error:
            with self.assertRaises(SystemExit) as stopped:
                main(["coding-project-check", "--project", str(self.project),
                      "--worktree", str(self.worktree)])
            self.assertEqual(stopped.exception.code, 1)
            self.assertIn("host home", error.getvalue())

    def test_launch_mounts_only_project_and_starts_harness_in_task_worktree(self):
        output = subprocess.check_output
        real_run = subprocess.run

        def external(command, **kwargs):
            if command[0] == "git":
                return output(command, **kwargs)
            if command == ["openshell", "--version"]:
                return "openshell 0.1.11\n"
            return json.dumps({"version": "0.1.11", "server": "https://127.0.0.1:17670",
                               "compute_drivers": [{"name": "docker"}]})

        def execute(command, **kwargs):
            if command[0] == "git":
                return real_run(command, **kwargs)
            return subprocess.CompletedProcess(command, 0)

        with patch("subprocess.check_output", side_effect=external), \
                patch("subprocess.run", side_effect=execute) as run:
            main(["coding-launch", "--project", str(self.project), "--worktree", str(self.worktree),
                  "--harness", "codex", "--name", "project-codex", "--gateway", "coding", "--api-key"])
            command = run.call_args.args[0]
            mounts = json.loads(command[command.index("--driver-config-json") + 1])
            self.assertEqual(mounts, {"docker": {"mounts": [
                {"type": "bind", "source": str(self.project), "target": str(self.project), "read_only": False}]}})
            self.assertEqual(command[command.index("--") + 1:],
                             ["/usr/local/bin/breakwater-start", str(self.worktree)])
            self.assertIn("--no-auto-providers", command)
            self.assertNotIn("--upload", command)

    def launch(self, project, on_openshell=lambda: None):
        """Launch with a simulated OpenShell; return the mounts, the writable paths, and the workdir."""
        output = subprocess.check_output
        real_run = subprocess.run
        writable = []

        def external(command, **kwargs):
            if command[0] == "git":
                return output(command, **kwargs)
            on_openshell()
            if command == ["openshell", "--version"]:
                return "openshell 0.1.11\n"
            return json.dumps({"version": "0.1.11", "server": "https://127.0.0.1:17670",
                               "compute_drivers": [{"name": "docker"}]})

        def execute(command, **kwargs):
            if command[0] == "git":
                return real_run(command, **kwargs)
            on_openshell()
            policy = json.loads(Path(command[command.index("--policy") + 1]).read_text())
            writable.extend(policy["filesystem_policy"]["read_write"])
            return subprocess.CompletedProcess(command, 0)

        with patch("subprocess.check_output", side_effect=external), \
                patch("subprocess.run", side_effect=execute) as run:
            main(["coding-launch", "--project", str(project), "--worktree", str(project / "task"),
                  "--harness", "codex", "--name", "task-codex", "--gateway", "coding", "--api-key"])
            command = run.call_args.args[0]
        mounts = json.loads(command[command.index("--driver-config-json") + 1])["docker"]["mounts"]
        return mounts, writable, command[-1]

    def record(self, project):
        """Make Git record the task worktree under another path of the same project."""
        (self.worktree / ".git").write_text(f"gitdir: {project / '.bare' / 'worktrees' / 'task'}\n")
        (self.project / ".bare/worktrees/task/gitdir").write_text(f"{project / 'task' / '.git'}\n")

    def test_linked_project_path_mounts_the_resolved_project(self):
        link = Path(self.temporary.name) / "link-project"
        link.symlink_to(self.project, target_is_directory=True)
        self.record(link)
        mounts, writable, workdir = self.launch(link)
        self.assertEqual(mounts, [{"type": "bind", "source": str(self.project.resolve()),
                                   "target": str(link), "read_only": False}])
        self.assertEqual(writable, ["/tmp", "/dev/null", "/home/sandbox", "/workspace", str(link)])
        self.assertEqual(workdir, str(link / "task"))

    def test_recorded_path_must_be_the_given_or_the_resolved_project(self):
        (self.project / "link").symlink_to(self.project, target_is_directory=True)
        (self.project / "folder").mkdir()
        for recorded in (self.project / "link", self.project / "folder" / ".."):
            self.record(recorded)
            with self.subTest(recorded=recorded), contextlib.redirect_stderr(io.StringIO()) as error:
                with self.assertRaises(SystemExit) as stopped:
                    self.launch(self.project, on_openshell=lambda: self.fail("OpenShell was contacted"))
                self.assertEqual(stopped.exception.code, 1)
                self.assertIn("checked project", error.getvalue())
                self.assertIn(str(recorded), error.getvalue())

    def test_any_link_is_accepted_when_git_recorded_the_resolved_project(self):
        link = Path(self.temporary.name) / "link-project"
        link.symlink_to(self.project, target_is_directory=True)
        mounts, writable, workdir = self.launch(link)
        self.assertEqual(mounts, [{"type": "bind", "source": str(self.project),
                                   "target": str(self.project), "read_only": False}])
        self.assertEqual(writable[-1], str(self.project))
        self.assertEqual(workdir, str(self.worktree))

    def test_launch_mounts_the_project_that_was_checked(self):
        other = self.project.with_name("other")
        shutil.copytree(self.project, other, symlinks=True)
        (other / "task/.git").write_text(f"gitdir: {other / '.bare' / 'worktrees' / 'task'}\n")
        link = self.project.with_name("link-project")
        link.symlink_to(self.project, target_is_directory=True)
        walk = os.walk

        def change_link(*args, **kwargs):
            link.unlink()
            link.symlink_to(other, target_is_directory=True)
            return walk(*args, **kwargs)

        with patch("boilerplate.coding.os.walk", side_effect=change_link):
            mounts, writable, _ = self.launch(link)
        self.assertEqual(mounts, [{"type": "bind", "source": str(self.project),
                                   "target": str(self.project), "read_only": False}])
        self.assertEqual(writable[-1], str(self.project))

    def test_policy_and_mount_use_the_same_checked_project_path(self):
        other = Path(self.temporary.name) / "other"
        mounts, writable, _ = self.launch(self.project, on_openshell=lambda: self.record(other))
        self.assertEqual(mounts[0]["target"], str(self.project))
        self.assertEqual(writable, ["/tmp", "/dev/null", "/home/sandbox", "/workspace", str(self.project)])

    def test_launch_refuses_the_host_home_before_openshell(self):
        with patch("pathlib.Path.home", return_value=self.project), \
                patch("subprocess.run") as run, patch("subprocess.check_output") as output, \
                contextlib.redirect_stderr(io.StringIO()) as error:
            with self.assertRaises(SystemExit) as stopped:
                main(["coding-launch", "--project", str(self.project), "--worktree", str(self.worktree),
                      "--harness", "codex", "--name", "home-codex", "--gateway", "coding"])
            self.assertEqual(stopped.exception.code, 1)
            self.assertIn("host home", error.getvalue())
            run.assert_not_called()
            output.assert_not_called()

    def test_divergent_bare_symlink_is_refused_before_openshell(self):
        other = Path(self.temporary.name) / "other-home"
        other.mkdir()
        (other / ".env").write_text("SECRET=1\n")
        (other / ".bare").symlink_to(self.project / ".bare")
        (self.worktree / ".git").write_text(f"gitdir: {other / '.bare' / 'worktrees' / 'task'}\n")
        real_run = subprocess.run

        def execute(command, **kwargs):
            self.assertEqual(command[0], "git", "divergent project contacted the runtime")
            return real_run(command, **kwargs)

        with patch("subprocess.run", side_effect=execute), \
                contextlib.redirect_stderr(io.StringIO()) as error:
            with self.assertRaises(SystemExit) as stopped:
                main(["coding-launch", "--project", str(self.project), "--worktree", str(self.worktree),
                      "--harness", "codex", "--name", "other-codex", "--gateway", "coding"])
            self.assertEqual(stopped.exception.code, 1)
            self.assertIn("checked project", error.getvalue())

    def test_blocked_project_is_refused_before_openshell_is_contacted(self):
        (self.worktree / ".env").touch(mode=0)
        real_run = subprocess.run

        def execute(command, **kwargs):
            self.assertEqual(command[0], "git", "refused project contacted the runtime")
            return real_run(command, **kwargs)

        with patch("subprocess.run", side_effect=execute), contextlib.redirect_stderr(io.StringIO()) as error:
            with self.assertRaises(SystemExit) as stopped:
                main(["coding-launch", "--project", str(self.project), "--worktree", str(self.worktree),
                      "--harness", "grok", "--name", "project-grok", "--gateway", "coding"])
            self.assertEqual(stopped.exception.code, 1)
            self.assertIn("credential filename", error.getvalue())

    def test_launch_refuses_non_docker_gateway_driver(self):
        output = subprocess.check_output
        real_run = subprocess.run

        def external(command, **kwargs):
            if command[0] == "git":
                return output(command, **kwargs)
            if command == ["openshell", "--version"]:
                return "openshell 0.1.11\n"
            return json.dumps({"version": "0.1.11", "server": "https://127.0.0.1:17670",
                               "compute_drivers": [{"name": "vm"}]})

        def execute(command, **kwargs):
            if command[0] == "git":
                return real_run(command, **kwargs)
            self.fail(f"unexpected subprocess.run call: {command}")

        with patch("subprocess.check_output", side_effect=external), \
                patch("subprocess.run", side_effect=execute), \
                contextlib.redirect_stderr(io.StringIO()) as error:
            with self.assertRaises(SystemExit) as stopped:
                main(["coding-launch", "--project", str(self.project), "--worktree", str(self.worktree),
                      "--harness", "codex", "--name", "task-codex", "--gateway", "coding", "--api-key"])
            self.assertEqual(stopped.exception.code, 1)
            self.assertIn("docker driver", error.getvalue())

    @unittest.skipUnless(os.environ.get("BREAKWATER_IMAGE_TESTS"), "requires built images and Docker")
    def test_mounted_task_retains_access_to_its_bare_git_metadata(self):
        output = subprocess.check_output
        real_run = subprocess.run

        def external(command, **kwargs):
            if command[0] == "git":
                return output(command, **kwargs)
            if command == ["openshell", "--version"]:
                return "openshell 0.1.11\n"
            return json.dumps({"version": "0.1.11", "server": "https://127.0.0.1:17670",
                               "compute_drivers": [{"name": "docker"}]})

        def execute(command, **kwargs):
            if command[0] == "git":
                return real_run(command, **kwargs)
            mount = json.loads(command[command.index("--driver-config-json") + 1])["docker"]["mounts"][0]
            destination = command[command.index("--") + 2]
            result = real_run(["docker", "--config", "/tmp/breakwater-docker-empty", "run", "--rm",
                               "--network", "none", "--mount",
                               f'type=bind,source={mount["source"]},target={mount["target"]}',
                               "local/breakwater-codex:pinned", "git", "-C", destination,
                               "rev-parse", "--show-toplevel"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), str(self.worktree))
            return result

        with patch("subprocess.check_output", side_effect=external), patch("subprocess.run", side_effect=execute):
            main(["coding-launch", "--project", str(self.project), "--worktree", str(self.worktree),
                  "--harness", "codex", "--name", "project-codex", "--gateway", "coding", "--api-key"])


class CodingSubscriptions(unittest.TestCase):
    def setUp(self):
        CodingProject.setUp(self)
        self.home = Path(self.temporary.name).resolve() / "host-home"
        self.home.mkdir()
        self.runtime = Path(self.temporary.name).resolve() / "runtime"
        self.runtime.mkdir()
        self.log = self.runtime / "calls.jsonl"
        self.state = self.runtime / "sandboxes.json"
        self.state.write_text("[]")
        fake = self.runtime / "openshell"
        fake.write_text('''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
root = Path(os.environ["BREAKWATER_TEST_RUNTIME"])
endpoint = os.environ.get("OPENSHELL_GATEWAY_ENDPOINT", "https://127.0.0.1:17670")
state = root / ("sandboxes.json" if endpoint == "https://127.0.0.1:17670" else "endpoint-sandboxes.json")
if not state.exists():
    state.write_text("[]")
with (root / "calls.jsonl").open("a") as stream:
    call = {"args": args}
    if "--policy" in args:
        call["policy"] = json.loads(Path(args[args.index("--policy") + 1]).read_text())
    stream.write(json.dumps(call) + "\\n")
if args == ["--version"]:
    print("openshell 0.1.11")
elif "info" in args:
    print(json.dumps({"version": "0.1.11", "server": endpoint,
                      "compute_drivers": [{"name": os.environ.get("BREAKWATER_TEST_DRIVER", "docker") }]}))
elif "list" in args:
    if os.environ.get("BREAKWATER_TEST_LIST_EXIT"):
        sys.exit(3)
    print(json.dumps({"sandboxes": json.loads(state.read_text()), "next_page_token": ""}))
elif "create" in args:
    if os.environ.get("BREAKWATER_TEST_HOLD_BEFORE_CREATE"):
        import time
        deadline = time.monotonic() + 8
        while not (root / "release").exists() and time.monotonic() < deadline:
            time.sleep(0.02)
    name = args[args.index("--name") + 1]
    records = json.loads(state.read_text())
    records.append({"name": name, "phase": "Running"})
    state.write_text(json.dumps(records))
    if os.environ.get("BREAKWATER_TEST_HOLD"):
        import time
        deadline = time.monotonic() + 8
        while not (root / "release").exists() and time.monotonic() < deadline:
            time.sleep(0.02)
    if "--tty" in args and int(os.environ.get("BREAKWATER_TEST_EXIT", "0")) == 0 and not os.environ.get("BREAKWATER_TEST_NO_LOGIN_SAVE"):
        mounts = json.loads(args[args.index("--driver-config-json") + 1])["docker"]["mounts"]
        home = Path(next(m["source"] for m in mounts if m["target"] == "/home/sandbox"))
        relative = {"codex": ".codex/auth.json", "grok": ".grok/auth.json", "claude": ".claude/.credentials.json"}[home.name]
        auth = home / relative
        auth.parent.mkdir(parents=True, exist_ok=True)
        auth.write_text("synthetic login fixture")
    sys.exit(int(os.environ.get("BREAKWATER_TEST_EXIT", "0")))
elif "delete" in args:
    state.write_text(json.dumps([s for s in json.loads(state.read_text()) if s["name"] != args[-1]]))
else:
    sys.exit("unexpected fake runtime command")
''')
        fake.chmod(0o755)
        self.env = {**os.environ, "HOME": str(self.home),
                    "PATH": str(self.runtime) + os.pathsep + os.environ["PATH"],
                    "BREAKWATER_TEST_RUNTIME": str(self.runtime)}

    def cli(self, command="coding-launch", harness="codex", name="task-codex", extra=()):
        args = [str(ROOT / "setup"), command, "--gateway", "coding",
                "--harness", harness, "--name", name]
        if command == "coding-launch":
            args += ["--project", str(self.project), "--worktree", str(self.worktree)]
        return subprocess.run(args + list(extra), env=self.env, capture_output=True, text=True)

    def calls(self, operation):
        return [call for call in map(json.loads, self.log.read_text().splitlines())
                if operation in call["args"]]

    def saved_login(self, harness="codex"):
        relative = {"codex": ".codex/auth.json", "grok": ".grok/auth.json",
                    "claude": ".claude/.credentials.json"}[harness]
        path = self.home / ".local/state/breakwater/harness-homes" / harness / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("synthetic login fixture")

    def test_oversized_sandbox_names_are_refused_before_runtime_contact(self):
        self.saved_login()
        for command in ("coding-login", "coding-launch"):
            for length in (20, 63):
                with self.subTest(command=command, length=length):
                    result = self.cli(command=command, name="a" * length)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("19 characters", result.stderr)
                    self.assertFalse(self.log.exists())

    def test_gateway_maximum_name_length_is_accepted_for_login_and_launch(self):
        self.saved_login()
        for command in ("coding-login", "coding-launch"):
            with self.subTest(command=command):
                result = self.cli(command=command, name="a" * 19)
                self.assertEqual(result.returncode, 0, result.stderr)
                args = self.calls("create")[-1]["args"]
                self.assertEqual(args[args.index("--name") + 1], "a" * 19)

    def test_docker_codex_defaults_to_a_private_subscription_home_and_github_only(self):
        self.saved_login()
        result = self.cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        args = self.calls("create")[0]["args"]
        mounts = json.loads(args[args.index("--driver-config-json") + 1])["docker"]["mounts"]
        saved = self.home / ".local/state/breakwater/harness-homes/codex"
        self.assertEqual(mounts, [
            {"type": "bind", "source": str(self.project), "target": str(self.project), "read_only": False},
            {"type": "bind", "source": str(saved), "target": "/home/sandbox", "read_only": False}])
        self.assertEqual(saved.stat().st_mode & 0o777, 0o700)
        self.assertEqual([args[i + 1] for i, value in enumerate(args) if value == "--provider"],
                         ["breakwater-github"])
        self.assertIn("BREAKWATER_SUBSCRIPTION=1", args)
        self.assertIn("HOME=/home/sandbox", args)

    def test_api_key_flag_keeps_subscription_home_unmounted_for_every_harness(self):
        for harness in ("codex", "grok", "claude", "kilo", "muse"):
            with self.subTest(harness=harness):
                result = self.cli(harness=harness, name="api-" + harness, extra=["--api-key"])
                self.assertEqual(result.returncode, 0, result.stderr)
                args = self.calls("create")[-1]["args"]
                mounts = json.loads(args[args.index("--driver-config-json") + 1])["docker"]["mounts"]
                self.assertEqual([m["target"] for m in mounts], [str(self.project)])
                self.assertEqual([args[i+1] for i, value in enumerate(args) if value == "--provider"],
                                 ["breakwater-" + harness, "breakwater-github"])
                self.assertNotIn("BREAKWATER_SUBSCRIPTION=1", args)
                self.assertIn("HOME=/home/sandbox", args)
        self.assertFalse((self.home / ".local/state/breakwater").exists())

    def test_project_bind_refuses_subscription_storage_for_every_authentication_mode(self):
        for location in (".", "harness-homes/grok/.grok"):
            self.home = Path(self.temporary.name).resolve() / ("host-home-state" if location == "." else "host-home-nested")
            self.home.mkdir()
            self.env["HOME"] = str(self.home)
            project = self.home / ".local/state/breakwater" / location
            project.parent.mkdir(parents=True)
            self.project.rename(project)
            self.project = project
            self.worktree = project / "task"
            subprocess.run(["git", "--git-dir", str(project / ".bare"), "worktree", "repair",
                            str(self.worktree)], check=True, capture_output=True)
            for harness, relative in (("codex", ".codex/auth.json"), ("grok", ".grok/auth.json"),
                                      ("claude", ".claude/.credentials.json")):
                auth = self.home / ".local/state/breakwater/harness-homes" / harness / relative
                auth.parent.mkdir(parents=True, exist_ok=True)
                auth.write_text("synthetic login fixture")
            check = subprocess.run([str(ROOT / "setup"), "coding-project-check", "--project", str(project),
                                    "--worktree", str(self.worktree)], env=self.env,
                                   capture_output=True, text=True)
            self.assertNotEqual(check.returncode, 0, check.stdout + check.stderr)
            self.assertIn("subscription home", check.stderr)
            for harness in ("codex", "grok", "claude", "kilo", "muse"):
                for api in ((True, False) if harness in ("codex", "grok", "claude") else (True,)):
                    with self.subTest(location=location, harness=harness, api_key=api):
                        refused = self.cli(harness=harness, extra=["--api-key"] if api else [])
                        self.assertNotEqual(refused.returncode, 0, refused.stdout + refused.stderr)
                        self.assertIn("subscription home", refused.stderr)
        self.assertFalse(self.log.exists(), "refused project reached OpenShell")

    def test_login_is_an_attached_main_process_and_success_deletes_only_its_sandbox(self):
        commands = {"codex": ["login", "--device-auth"],
                    "grok": ["login", "--oauth", "--device-auth"], "claude": ["auth", "login"]}
        for harness, command in commands.items():
            with self.subTest(harness=harness):
                result = self.cli("coding-login", harness, "login-" + harness)
                self.assertEqual(result.returncode, 0, result.stderr)
                args = self.calls("create")[-1]["args"]
                mounts = json.loads(args[args.index("--driver-config-json") + 1])["docker"]["mounts"]
                self.assertEqual([m["target"] for m in mounts], ["/home/sandbox"])
                self.assertEqual(args[args.index("--") + 1:],
                                 ["/usr/local/bin/breakwater-start", "/workspace"] + command)
                self.assertIn("--tty", args)
                self.assertIn("HOME=/home/sandbox", args)
                self.assertNotIn("--provider", args)
                self.assertNotIn("--no-keep", args)
                self.assertEqual(self.calls("delete")[-1]["args"][-1], "login-" + harness)

    def test_successful_login_without_saved_session_keeps_its_sandbox(self):
        self.env["BREAKWATER_TEST_NO_LOGIN_SAVE"] = "1"
        for harness in ("codex", "grok", "claude"):
            with self.subTest(harness=harness):
                name = "login-" + harness
                result = self.cli("coding-login", harness, name)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("no saved subscription session", result.stderr)
                self.assertIn({"name": name, "phase": "Running"}, json.loads(self.state.read_text()))
                self.assertEqual(self.calls("delete"), [])

    def test_failed_login_reserves_its_home_until_removal_but_api_and_other_harnesses_can_run(self):
        self.env["BREAKWATER_TEST_EXIT"] = "7"
        failed = self.cli("coding-login", name="failed-login")
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(self.calls("delete"), [])
        self.env["BREAKWATER_TEST_EXIT"] = "0"
        blocked = self.cli(extra=["--gateway", "other-gateway"])
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("subscription home is in use", blocked.stderr)
        self.assertEqual(len(self.calls("create")), 1)
        self.assertEqual(self.cli(name="api-codex", extra=["--api-key"]).returncode, 0)
        self.saved_login("grok")
        self.assertEqual(self.cli(harness="grok", name="task-grok").returncode, 0)
        self.state.write_text("[]")
        self.saved_login()
        self.assertEqual(self.cli(name="next-codex").returncode, 0)

    def test_endpoint_override_cannot_bypass_a_retained_subscription_home(self):
        self.env["BREAKWATER_TEST_EXIT"] = "7"
        self.assertNotEqual(self.cli("coding-login", name="failed-login").returncode, 0)
        self.assertEqual(len(self.calls("create")), 1)
        self.saved_login()
        original_calls = self.log.read_text()
        original_state = self.state.read_text()
        for endpoint in ("https://127.0.0.1:17671", ""):
            self.env["OPENSHELL_GATEWAY_ENDPOINT"] = endpoint
            for command, extra in (("coding-login", []), ("coding-launch", []),
                                   ("coding-launch", ["--api-key"])):
                with self.subTest(endpoint=endpoint, command=command, extra=extra):
                    refused = self.cli(command, name="next-codex", extra=extra)
                    self.assertEqual(len(self.calls("create")), 1,
                                     "endpoint override created another sandbox using the reserved home")
                    self.assertNotEqual(refused.returncode, 0)
                    self.assertIn("unset OPENSHELL_GATEWAY_ENDPOINT", refused.stderr)
                    self.assertEqual(self.log.read_text(), original_calls)
                    self.assertEqual(self.state.read_text(), original_state)

    def test_subscription_policy_allows_pinned_auth_and_inference_hosts_only_for_its_cli(self):
        hosts = {"codex": {"auth.openai.com", "chatgpt.com"},
                 "grok": {"auth.x.ai", "accounts.x.ai", "cli-chat-proxy.grok.com"},
                 "claude": {"platform.claude.com", "claude.com", "claude.ai", "api.anthropic.com"}}
        for harness, expected in hosts.items():
            with self.subTest(harness=harness):
                self.saved_login(harness)
                result = self.cli(harness=harness, name="policy-" + harness)
                self.assertEqual(result.returncode, 0, result.stderr)
                network = self.calls("create")[-1]["policy"]["network_policies"]
                self.assertEqual({e["host"] for key, rule in network.items() if key != "github"
                                  for e in rule["endpoints"]}, expected)
                for key, rule in network.items():
                    if key != "github":
                        self.assertEqual(rule["binaries"], [{"path": "/usr/local/bin/" + harness}])
                        self.assertTrue(all(e["port"] == 443 for e in rule["endpoints"]))
                self.state.write_text("[]")
                result = self.cli("coding-login", harness=harness, name="policy-login-" + harness)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn("github", self.calls("create")[-1]["policy"]["network_policies"])

    def test_two_simultaneous_launches_cannot_use_the_same_home(self):
        command = [str(ROOT / "setup"), "coding-login", "--gateway", "coding",
                   "--harness", "codex", "--name", "first-login"]
        process = subprocess.Popen(command, env={**self.env, "BREAKWATER_TEST_HOLD": "1"},
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 5
            while (not self.log.exists() or not self.calls("create")) and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertTrue(self.calls("create"), "first launch never reached create")
            result = self.cli("coding-login", name="second-login")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("subscription home is in use", result.stderr)
            self.assertEqual(len(self.calls("create")), 1)
        finally:
            (self.runtime / "release").touch()
            stdout, stderr = process.communicate(timeout=10)
        self.assertEqual(process.returncode, 0, stdout + stderr)

    def test_unreachable_previous_gateway_refuses_home_reuse(self):
        self.saved_login()
        self.assertEqual(self.cli().returncode, 0)
        self.env["BREAKWATER_TEST_LIST_EXIT"] = "1"
        result = self.cli("coding-login", name="next-login")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(self.calls("create")), 1)

    def test_interrupted_launcher_keeps_its_inflight_create_locked(self):
        command = [str(ROOT / "setup"), "coding-login", "--gateway", "coding",
                   "--harness", "codex", "--name", "inflight-login"]
        process = subprocess.Popen(command, env={**self.env, "BREAKWATER_TEST_HOLD_BEFORE_CREATE": "1"},
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 5
            while (not self.log.exists() or not self.calls("create")) and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertTrue(self.calls("create"))
            process.terminate()
            process.wait(timeout=5)
            result = self.cli("coding-login", name="racing-login")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("subscription home is in use", result.stderr)
            self.assertEqual(len(self.calls("create")), 1)
        finally:
            (self.runtime / "release").touch()
            process.communicate(timeout=10)

    def test_subscription_home_symlink_is_refused_without_mounting_another_host_directory(self):
        home = self.home / ".local/state/breakwater/harness-homes/codex"
        home.parent.mkdir(parents=True)
        other = Path(self.temporary.name).resolve() / "other-directory"
        other.mkdir()
        home.symlink_to(other, target_is_directory=True)
        result = self.cli("coding-login")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("symlinks", result.stderr)
        self.assertEqual(self.calls("create"), [])

    def test_project_without_saved_login_requires_the_separate_login_command(self):
        result = self.cli()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("coding-login", result.stderr)
        self.assertEqual(self.calls("create"), [])


@unittest.skipUnless(os.environ.get("BREAKWATER_ARTIFACTS_DIR"), "set BREAKWATER_ARTIFACTS_DIR to exact pinned artifacts")
class CodingImages(unittest.TestCase):
    def test_generated_codex_exec_keeps_isolation_with_subcommand_config(self):
        base = ["exec", "--json", "--skip-git-repo-check", "-c", 'approval_policy="never"']
        prompt = "Inspect permissions without external inference."
        cases = [
            ("default", [*base, prompt], "danger-full-access"),
            ("root", ["--sandbox", "read-only", *base, prompt], "read-only"),
            ("child", [*base, "--sandbox", "read-only", prompt], "read-only"),
            ("equals", ["--sandbox=read-only", *base, prompt], "read-only"),
            ("short", ["-s", "read-only", *base, prompt], "read-only"),
            ("compact", ["-sread-only", *base, prompt], "read-only"),
            ("bypass", ["--dangerously-bypass-approvals-and-sandbox", *base, prompt], "danger-full-access"),
            ("yolo", ["--yolo", *base, prompt], "danger-full-access"),
            ("approve", ["--approve-for-me", *base, prompt], "workspace-write"),
            ("separator", [*base, "--", "--sandbox=read-only"], "danger-full-access"),
        ]
        for name, arguments, expected in cases:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                dest = root / "coding"
                result = subprocess.run([str(ROOT / "setup"), "coding-setup", "--dest", str(dest)],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                home = root / "home"
                config = home / ".codex/config.toml"
                config.parent.mkdir(parents=True)
                # Turn setup records permissions before the closed local endpoint fails.
                config.write_text('''sandbox_mode = "workspace-write"
model = "offline-probe"
model_provider = "offline-probe"
[model_providers.offline-probe]
name = "offline-probe"
base_url = "http://127.0.0.1:1/v1"
wire_api = "responses"
requires_openai_auth = false
request_max_retries = 0
stream_max_retries = 0
''')
                saved_config = config.read_bytes()
                script = dest / "harness-homes/codex/breakwater-start"
                codex = Path(os.environ["BREAKWATER_ARTIFACTS_DIR"]) / "bin/codex"
                script.write_text(script.read_text().replace("/usr/local/bin/codex", str(codex)))
                process = subprocess.Popen(
                    ["sh", str(script), str(root), *arguments],
                    env={"HOME": str(home), "PATH": os.environ["PATH"], "TMPDIR": str(root)},
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                    text=True)
                context = None
                try:
                    deadline = time.monotonic() + 10
                    while context is None and time.monotonic() < deadline:
                        for rollout in (home / ".codex/sessions").glob("**/*.jsonl"):
                            for line in rollout.read_text().splitlines():
                                try:
                                    event = json.loads(line)
                                except json.JSONDecodeError:
                                    continue  # The writer may not have finished the last line.
                                if event.get("type") == "turn_context":
                                    context = event["payload"]
                        if process.poll() is not None:
                            break
                        if context is None:
                            time.sleep(0.05)
                finally:
                    process.terminate()
                    try:
                        _, stderr = process.communicate(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        _, stderr = process.communicate()
                self.assertIsNotNone(context, stderr)
                self.assertEqual(context["sandbox_policy"]["type"], expected)
                self.assertEqual(config.read_bytes(), saved_config)

    @unittest.skipUnless(os.environ.get("BREAKWATER_IMAGE_TESTS"), "requires Docker and the local Breakwater base image")
    def test_subscription_image_startup_refreshes_a_saved_home_without_network_or_login(self):
        artifacts = os.environ["BREAKWATER_ARTIFACTS_DIR"]
        for harness, rules, auth in (("codex", ".codex/AGENTS.md", ".codex/auth.json"),
                                      ("grok", ".grok/AGENTS.md", ".grok/auth.json"),
                                      ("claude", ".claude/CLAUDE.md", ".claude/.credentials.json")):
            with self.subTest(harness=harness), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                context = root / "context"
                result = subprocess.run([str(ROOT / "setup"), "coding-image-context", "--harness", harness,
                    "--artifacts", artifacts, "--dest", str(context)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                config = root / "docker-config"
                config.mkdir()
                docker = ["docker", "--config", str(config)]
                tag = f"local/breakwater-subscription-test-{harness}:20261011"
                home = root / "saved-home"
                (home / auth).parent.mkdir(parents=True)
                (home / auth).write_text('{"fixture": "saved login"}')
                for revision in ("first image", "rebuilt image"):
                    (context / harness / "home" / rules).write_text(revision)
                    result = subprocess.run(docker + ["build", "--network", "none", "--tag", tag,
                        str(context / harness)], capture_output=True, text=True, timeout=120)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    result = subprocess.run(docker + ["run", "--rm", "--network", "none", "--mount",
                        f"type=bind,source={home},target=/home/sandbox", "--env", "BREAKWATER_SUBSCRIPTION=1",
                        tag, "/usr/local/bin/breakwater-start", "/workspace", "--version"],
                        capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual((home / rules).read_text(), revision)
                    self.assertEqual((home / auth).read_text(), '{"fixture": "saved login"}')
                    skill = {"codex": ".agents", "grok": ".grok", "claude": ".claude"}[harness]
                    self.assertEqual((home / skill / "skills/tdd/SKILL.md").read_text(),
                                     (ROOT / "coding/skills/tdd/SKILL.md").read_text())

    def test_each_context_has_only_its_harness_with_baked_rules_and_skills(self):
        artifacts = os.environ.get("BREAKWATER_ARTIFACTS_DIR")
        assert artifacts is not None
        for harness, rules, skills in (("claude", ".claude/CLAUDE.md", ".claude/skills"),
                                       ("codex", ".codex/AGENTS.md", ".agents/skills"),
                                       ("grok", ".grok/AGENTS.md", ".grok/skills"),
                                       ("muse", ".config/muse/AGENTS.md", ".config/muse/skills"),
                                       ("kilo", ".config/kilo/AGENTS.md", ".kilo/skills")):
            with self.subTest(harness=harness), tempfile.TemporaryDirectory() as temporary:
                dest = Path(temporary) / "context"
                result = subprocess.run([str(ROOT / "setup"), "coding-image-context", "--harness", harness,
                                         "--artifacts", artifacts, "--dest", str(dest)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                image = dest / harness
                expected = {harness, "codex-code-mode-host"} if harness == "codex" else {harness}
                self.assertEqual({p.name for p in (image / "bin").iterdir()}, expected)
                self.assertEqual((image / "home" / rules).read_text(),
                                 (ROOT / "docs/shared-instructions.md").read_text())
                self.assertEqual({p.name for p in (image / "home" / skills).iterdir()},
                                 {"implement", "tdd", "code-review", "pr"})
