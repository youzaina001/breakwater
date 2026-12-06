---
status: accepted
---

# Upgrade OpenShell pin from v0.1.3 to v0.1.11

Breakwater upgrades its pinned upstream OpenShell release from **v0.1.3**
(`e1f3c82caa3ed3b65de22889ae7ef32a774878ef`) to **v0.1.11**
(`2b03ec2d43c574ebe8df85426ddb7ceb98fc50c2`) in `ai-openshell/openshell`,
verified with the pinned `install.sh` SHA-256 digest
`83d3bdc5ef140ccfa4cdbca02a0777b8754ebf560d44645b626022db975f97d8`.

## Runtime image registry and retained Docker tradeoffs

Upstream `v0.1.11` publishes OpenShell's Docker runtime images under
`quay.io/ai-openshell/` instead of the prior `v0.1.3` NVIDIA GHCR package registry:

- `sandbox_runtime_image = "quay.io/ai-openshell/sandbox:0.1.11"`
- `supervisor_image = "quay.io/ai-openshell/supervisor:0.1.11"`

The default base image (`nvcr.io/nvidia/base/ubuntu:24.04`), schema `version = 2`,
`allow_driver_config = true`, `enable_bind_mounts = true`,
`image_pull_policy = "if_not_present"`, and
`[openshell.drivers.docker.resource_admission] enabled = false` remain required.
In `v0.1.11`, raw host bind mounts still have no trusted label resolver and
are rejected when admission enforcement stays enabled.

Sources:
[OpenShell v0.1.11 image defaults](https://github.com/ai-openshell/openshell/blob/2b03ec2d43c574ebe8df85426ddb7ceb98fc50c2/crates/openshell-core/src/config.rs)
and
[OpenShell v0.1.11 gateway configuration reference](https://github.com/ai-openshell/openshell/blob/2b03ec2d43c574ebe8df85426ddb7ceb98fc50c2/docs/how-it-works/gateways/configuration.mdx).

## Considered options

- Stay pinned on `v0.1.3` with the legacy GHCR image references.
- Track floating `main` or pre-release `v0.1.12-pre.*` tags.
- Upgrade the curated pin to the latest stable tagged release (`v0.1.11`).

## Consequences

- Existing workstations running `v0.1.3` must upgrade the host OpenShell
  packages via `./setup coding-install` and regenerate `breakwater-docker.toml`
  from `./setup coding-setup` before calling `coding-launch`, because the
  launcher enforces exact client and gateway version equality (`0.1.11`).
- Earlier live checks recorded against `v0.1.3` do not prove `v0.1.11` host
  gateway compatibility; live `v0.1.11` gateway, image pull/build, and Codex
  acceptance remain separate operator checks.
