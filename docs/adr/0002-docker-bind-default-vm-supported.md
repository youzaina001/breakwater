---
status: superseded
---

> **Superseded by [ADR 0005](0005-docker-only-openshell-public-scope.md).**
> Breakwater now ships the Docker OpenShell profile only; the legacy VM gateway
> profile and local guest were removed from public scope.

# Docker bind-mount is the coding default; MicroVM remains supported

Pinned OpenShell v0.1.3 documents host bind mounts for Docker/Podman
(`enable_bind_mounts`, and they can bypass filesystem policy). The MicroVM
driver documents no extra host-directory share; extra virtiofs was still a
feature request. Daily coding needs a live unique project folder, so the
**default coding gateway is Docker** with a read-write bind of
`$PROJECTS/<name>/` only, never `$HOME`.

Breakwater still **ships a MicroVM gateway profile** with no extra host share
(and the existing `offline-agent` libvirt guest). Host-check uses MicroVM
only when that profile is selected and KVM (or macOS Hypervisor) exists;
missing KVM must not silently switch a MicroVM session onto Docker.

**Considered options:** MicroVM-only and clone/upload until VM mounts exist;
two equal create paths with a `--mount-project` flag; wait for a later
OpenShell pin that adds VM directory mounts.

**Consequences:** Coding sandboxes are containers, not MicroVMs. Bind mounts
are an explicit isolation trade. A later OpenShell pin could restore
MicroVM + one project share without changing the folder layout.
