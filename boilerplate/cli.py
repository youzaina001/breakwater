"""CLI entry for Docker OpenShell coding-agent setup and launches."""
import argparse
import subprocess
from pathlib import Path


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="boilerplate")
    commands = parser.add_subparsers(dest="command", required=True)
    coding_setup = commands.add_parser("coding-setup", help="write Docker OpenShell coding profiles and policies")
    coding_setup.add_argument("--dest", required=True, type=Path)
    coding_project = commands.add_parser("coding-project-check", help="check project layout and credential filenames")
    coding_project.add_argument("--project", required=True, type=Path)
    coding_project.add_argument("--worktree", required=True, type=Path)
    commands.add_parser("coding-install", help="install pinned OpenShell using its verified vendor installer")
    commands.add_parser("coding-host-check", help="check the Docker coding runtime without changing it")
    from boilerplate.coding import HARNESSES, SUBSCRIPTIONS
    coding_login = commands.add_parser("coding-login", help="log into a Docker subscription home, then delete the successful login sandbox")
    coding_login.add_argument("--harness", choices=SUBSCRIPTIONS, required=True)
    coding_login.add_argument("--name", required=True)
    coding_login.add_argument("--gateway", required=True)
    coding_login.add_argument("--image")
    coding_launch = commands.add_parser("coding-launch", help="start a harness as an OpenShell main process")
    coding_launch.add_argument("--harness", choices=HARNESSES, required=True)
    coding_launch.add_argument("--name", required=True)
    coding_launch.add_argument("--gateway", required=True)
    coding_launch.add_argument("--project", type=Path)
    coding_launch.add_argument("--worktree", type=Path)
    coding_launch.add_argument("--image")
    coding_launch.add_argument("--provider", action="append", default=[])
    coding_launch.add_argument("--api-key", action="store_true", help="use gateway API providers without a subscription home")
    coding_launch.add_argument("harness_args", nargs=argparse.REMAINDER)
    for command, help_text in (("coding-image-context", "prepare one pinned harness image context"),
                               ("coding-build", "build one pinned harness image and the shared base")):
        coding_context = commands.add_parser(command, help=help_text)
        coding_context.add_argument("--harness", choices=HARNESSES, required=True)
        coding_context.add_argument("--artifacts", type=Path, required=True)
        coding_context.add_argument("--dest", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "coding-setup":
            from boilerplate import coding
            coding.setup(args.dest)
            print(f"Wrote OpenShell v{coding.VERSION} Docker profile: {args.dest}")
        elif args.command == "coding-project-check":
            from boilerplate.coding import project_check
            project_check(args.project, args.worktree)
            print("Project layout and credential filenames checked; contents and Git history remain the owner's responsibility.")
        elif args.command == "coding-install":
            from boilerplate import coding
            coding.install()
            print(f"Installed OpenShell v{coding.VERSION}; create providers in a host terminal.")
        elif args.command == "coding-host-check":
            from boilerplate.coding import host_check as coding_host_check
            coding_host_check()
            print("Host supports the Docker coding profile.")
        elif args.command == "coding-login":
            from boilerplate import coding
            coding.launch(args.harness, args.name, args.gateway, None, None,
                          args.image or f"local/breakwater-{args.harness}:pinned", [],
                          coding.LOGIN_COMMANDS[args.harness], login=True)
        elif args.command == "coding-launch":
            from boilerplate import coding
            arguments = args.harness_args
            if arguments[:1] == ["--"]:
                arguments = arguments[1:]
            coding.launch(args.harness, args.name, args.gateway, args.project,
                          args.worktree, args.image or f"local/breakwater-{args.harness}:pinned",
                          args.provider, arguments, api_key=args.api_key)
        elif args.command in ("coding-image-context", "coding-build"):
            from boilerplate import coding
            operation = coding.build if args.command == "coding-build" else coding.image_context
            operation(args.harness, args.artifacts, args.dest)
            print(f"Prepared {args.harness} image context: {args.dest}")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"STOP: {error}\n")
    return 0
