---
status: accepted
---

# Ship Docker-only OpenShell coding harnesses in public Breakwater

Supersedes [ADR 0002](0002-docker-bind-default-vm-supported.md).

Public **Breakwater** scopes down to the **Docker** OpenShell gateway profile
(`docker.toml`) and removes the legacy air-gapped local VM guest, its media and
domain generators, and the separate VM gateway profile (`--profile` and
`--repo`) from the public tree.

OpenShell remains pinned at **v0.1.3** (`e1f3c82`, upstream moved to
`ai-openshell/openshell` under Apache-2.0 / CNCF). Keeping a single Docker compute
driver simplifies configuration, eliminates unused KVM/Hypervisor code paths
and guest media tooling, and keeps the public repository focused on Docker
coding-agent sandboxes.

**Considered options:** Keep all three environments (Docker coding, MicroVM coding,
and air-gapped local guest); keep MicroVM alongside Docker without the local guest;
wait until OpenShell adds MicroVM virtiofs project sharing.

**Consequences:**

- `./setup coding-setup` writes `docker.toml`, provider profiles, policies, and
  harness build templates only.
- `./setup` without arguments prints CLI help (`exec python3 -m boilerplate --help`).
- `--profile` and `--repo` CLI options are removed; `launch` and `host-check`
  verify the gateway runs the `docker` compute driver.
- The Docker bind-mount caveats recorded in ADR 0002 remain active (`enable_bind_mounts = true`
  and `resource_admission.enabled = false`); see the threat model in [README.md](../../README.md)
  and [ADR 0004](0004-project-folder-harness-images-and-rules.md).
- Re-introducing MicroVM later can be evaluated once a newer upstream OpenShell release
  supports host project sharing without changing the unique project folder layout.
- The OpenShell pin was subsequently upgraded from `v0.1.3` to `v0.1.11` in
  [ADR 0006](0006-upgrade-openshell-v0.1.11.md).
