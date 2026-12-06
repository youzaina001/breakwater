# Domain Docs

How engineering workflows should consume this repo's domain documentation when exploring the codebase.

## Before exploring, read these

- **`GLOSSARY.md`** at the repo root for the project's canonical terms.
- **`docs/adr/`**: read ADRs that touch the area you are about to work in.

## File structure

```text
/
├── GLOSSARY.md
├── docs/adr/
│   ├── 0001-openshell-isolates-coding-agents.md
│   └── 0005-docker-only-openshell-public-scope.md
└── boilerplate/
```

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `GLOSSARY.md`. Do not drift to synonyms the glossary explicitly avoids.

## Flag ADR conflicts

If your output contradicts an existing ADR, surface it explicitly rather than silently overriding:

> Contradicts ADR-0005 (Docker-only OpenShell public scope), worth reopening because...
