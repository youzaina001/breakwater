# Security policy

## Reporting a vulnerability

If you find a security issue in Breakwater or an accidental disclosure in this repository:

1. Use GitHub private vulnerability reporting in the repository's **Security** tab when available.
2. Otherwise, open a short GitHub Issue describing only the location without posting credentials, keys, tokens, or exploit payloads, and request a private channel.

Do not post real credentials, private keys, or sensitive data in public Issues or Pull Requests.

## Scope and maintenance

Breakwater generates host gateway configuration, policies, and launcher invocations for upstream **OpenShell v0.1.11** (`ai-openshell/openshell`). Runtime container/network/policy enforcement bugs belong in upstream OpenShell unless caused by Breakwater's generated configuration, mounts, or preflight checks.

Breakwater is maintained on a best-effort basis.
