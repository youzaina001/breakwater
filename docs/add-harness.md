# Add a coding harness

A harness is a coding-agent CLI. Breakwater builds one image per harness and runs
the CLI as the main process of an OpenShell sandbox. Start with the existing
patterns in [boilerplate/coding.py](../boilerplate/coding.py) and the
[coding guide](sandboxed-agents.md).

## Checklist

1. **Register the CLI.** Add its name to `HARNESSES` and the matching host/key
   mappings in `boilerplate/coding.py`. The setup CLI uses those names.
2. **Pin its artifacts.** Add reviewed Linux amd64 checksums to
   [coding/artifacts.json](../coding/artifacts.json). Include any required helpers
   or runtimes in image-context generation. Keep binaries and secrets out of Git.
3. **Build its image.** Use the shared base and
   [Harness.Dockerfile](../coding/Harness.Dockerfile). Include only this CLI, its
   helpers, RTK, the shared instructions and required skills. OpenShell's stock
   image has no coding CLI.
4. **Set instruction paths.** Extend `write_harness_home` with the CLI's supported
   rule and skill locations. Load [shared instructions](shared-instructions.md)
   alongside the project's `AGENTS.md`. Do not copy the host's personal home.
5. **Define network access and providers.** Allow only the required binary paths
   and service hosts. Record provider names and credential environment variables.
   Keep API keys in gateway providers, out of images and `gateway.toml`.
   GitHub access remains read-only, including clone/fetch.
6. **Add subscription support only if needed.** Pin the login command, login and
   inference hosts, and saved-session file. Extend the home reservation and refresh
   behavior; preserve login state. Update [the login reference](subscription-auth.md).
   API launches (`--api-key` or API-only harnesses) must not mount a subscription home.
7. **Preserve the Docker project boundary.** Mount one credential-free project folder
   at its original path and start in the task worktree. Preserve the filename
   preflight and shared-project trust boundary.
8. **Verify the result.** Add failing coverage at the existing setup/launch boundary,
   implement the minimum, and run the relevant tests. Check shell execution without
   a model before a live session. Then verify instruction/skill loading, provider
   access and isolation with the actual pinned CLI. Record skips separately.

Update the coding guide's instruction-path table and authentication/provider
examples. Artifact, rule or skill changes require rebuilding the image.

## Launch through Breakwater

For a registered harness, use the public launcher:

```bash
./setup coding-launch --gateway coding --name project-new --harness NEW \
  --project /absolute/path/to/project --worktree /absolute/path/to/project/task
```

Replace `NEW` with the registered CLI name. The launcher supplies the image,
policy, providers and project bind, then starts `breakwater-start`, which execs
the CLI. Arguments after `--` go to that CLI. API-only harnesses need no login.

For the design and credential filename rules, see
[ADR 0004](adr/0004-project-folder-harness-images-and-rules.md).
