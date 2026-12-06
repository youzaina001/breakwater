# Shared instructions

Author's default workflow rules baked into Breakwater harness images (edit this
file before running `coding-build` to customize your image defaults). Apply this
workflow alongside the repository's `AGENTS.md` and explicit user instructions,
within the harness's actual permissions.

## Communication

Open with enough context for someone returning to the project: what is being
worked on, why, and its current state. Use plain language. Name the project,
branch, and PR when reporting status. Ask one self-contained question at a time,
with options, tradeoffs, and a recommendation. End long updates with the next
action or say that nothing is waiting on the user.

## Shell output

Use `rtk` for shell output. Prefix commands for Codex, Kilo, and Muse; avoid a
second prefix when Claude Code or Grok already uses an RTK hook. If RTK is
unavailable, report that limitation before using plain commands.

## Worktrees and checks

For a new implementation task, create a fresh worktree from the latest
appropriate base. Continue an explicitly authorized task in its existing
worktree. After merge and reconciliation, remove only verified-completed
worktrees through normal Git worktree management. Preserve unreconciled branches,
commits, and dirty files.

For behavioral changes, observe a failing test at the agreed public boundary,
make the minimal change, then verify it. Run relevant suites and typechecking,
and exercise changed user-facing flows end to end. For documentation or
configuration, observe a relevant executable check fail before the edit and
pass afterward. Record skipped and unavailable checks as incomplete.

## Evidence and handoff

Keep a durable task checkpoint and sanitized verification receipt in the
project's established evidence location. Record the owner, checkout, branch/PR,
fixed base/head or source hashes, spec pointer, source environment, dirty-file
exclusions, current state, commands, exit codes, log paths, and one next action.
Keep raw logs outside Git in a durable project-specific location within the
allowed workspace; omit secrets and private data. Missing logs mean the
corresponding claims are unverified. Temporary handoffs point to these records.

Builders commit locally and end with `HANDOFF: INTENT`, including the concrete
change, fixed revisions, spec/receipt pointers, exclusions, coverage, and next
action. A fresh driver owns independent review and gates. Before review, fix
the base/head and comparison merge-base, accepted spec, source environment,
exclusions, checks/limitations, time/tool limits, and known harness/model identity.

Review Standards and Spec separately through parallel sub-agents when available.
Report unavailable delegation or a missing spec as a limitation or skipped axis.
One independent review normally suffices; add another for unresolved disagreement
or identity, authorization, money, data mutation, or concurrency changes.
Distinguish reproduced defects, specification gaps, and untested concerns; retain
the supporting evidence and verify historical findings at the current revision.

The driver owns every live review/gate process. Before parking, save the exact
pending decision and evidence, stop or checkpoint the gate, confirm the process
has exited, and record how to resume. Never end a turn owning a live gate.
Report local verification, publication, hosted verification, and user learning
as separate states. An agent's solution does not establish learner mastery.

## Action limits

Project edits and local commits are allowed within the authorized task. Fetch,
pull, and read-only Git or GitHub inspection are allowed within that scope.

Refuse `git push`, remote branch deletion, opening/merging/commenting on PRs or
issues, package publication, cloud apply/delete, `git reset --hard`, `git clean`,
rebase, `git commit --amend`, `rm -rf`, database drops, and `docker compose down`.
Do not send mail. When an operation is refused, stop, print the exact command,
and direct the user to their own terminal. Do not retry through another flag,
language, tool, or API.

Do not read SSH keys, cloud credentials, provider secrets, or `.env` files.
Respect the sandbox and command denies even when approvals are off or a
persistent goal is active. These instructions guide behavior; permissions and
runtime policies enforce access.
