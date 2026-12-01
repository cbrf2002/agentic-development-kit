# Using the kit in another project

The kit does not have to sit inside the project it helps with. Choose how the project gets the rules.

| Mode | Command | Where rules live | Use when |
| --- | --- | --- | --- |
| Copy | `python scripts/bootstrap.py /path/to/project` | Copied into the project | The project should carry its own rules and share them with the team |
| Merge | `python scripts/bootstrap.py /path/to/project --merge-agents` | Copied, plus a marked block added to an existing `AGENTS.md` | The project already has an `AGENTS.md` you want to keep |
| Link | `python scripts/bootstrap.py /path/to/project --link` | Stay in the kit; the project gets a pointer block | One kit serves several projects on your machine |

Add `--dry-run` to see the changes first. Add `--profile security` to include the security-assessment prompts, standards and templates. The default `core` profile leaves them out.

## What gets installed

Every mode creates the project's own context files. They start as templates with `[PLACEHOLDERS]` to fill in.

| File | What it holds |
| --- | --- |
| `context/README.md` | Index of the context files |
| `context/current.md` | Current task, status, what's left |
| `context/requirements.md` | Expected behavior and acceptance criteria |
| `context/decisions.md` | Decisions made, with dates and reasons |
| `context/repositories.md` | Which repositories or folders the agent may touch |
| `context/verification.md` | How to check the work (test commands, etc.) |

What each mode adds to the project:

| | Copy (default) | Merge | Link |
| --- | --- | --- | --- |
| `context/` (the 6 files above) | ✓ | ✓ | ✓ |
| `AGENTS.md` | Full rules (if none exists) | Rules added in a marked block of the existing file | Short pointer block with the kit's path |
| `CLAUDE.md` (one line: `@AGENTS.md`) | ✓ | ✓ | ✓ |
| `prompts/` (master, implementation, review) | ✓ | ✓ | stays in the kit |
| `standards/` (code quality, evidence) | ✓ | ✓ | stays in the kit |
| `templates/` (task, review, pull request) | ✓ | ✓ | stays in the kit |
| `docs/agent-roles.md` | ✓ | ✓ | stays in the kit |

`--profile security` adds eight files in copy and merge modes: the security-assessment and report-finalization prompts, the security-reporting standard, and the scope, findings, test-results, ASVS matrix and security-report templates.

## What each mode changes

- **Existing files are never overwritten.** `AGENTS.md` is edited only with `--merge-agents` or `--link`, and only inside a block marked `agentic-development-kit:start` and `agentic-development-kit:end`. Running the command again refreshes that block and leaves the rest of the file alone.
- **`CLAUDE.md`** is created with the single line `@AGENTS.md` so Claude Code loads the rules. An existing `CLAUDE.md` is left alone, and the command reports if it does not import `AGENTS.md`. Other agents that read `AGENTS.md` need no extra file.
- **Link mode** creates only the project's own `context/` files. The pointer block holds the absolute path to the kit. Rules in the kit that mention `context/` refer to the project, not the kit.

## Link mode limits

- The path is specific to one machine, so a teammate or CI job needs the kit at the same place or their own copy of the pointer. Do not publish the path. Use copy mode for a repository that others will clone.
- The agent must be allowed to read the kit directory. For Claude Code, add the kit directory to the session. If the read fails, the pointer tells the agent to say so rather than guess.
- Agents treat the kit as read-only reference. Project facts, evidence and decisions belong in the project.

## Install through an agent

Open your coding agent (Claude Code, Codex, OpenCode, Copilot agent mode) in the target project and paste the prompt for the mode you want. Replace `<kit>` with the kit's absolute path, for example `C:\Dev\agentic-development-kit`. If `python` isn't your launcher, say which one to use (`py`, `uv run python`).

**Copy**

```text
Install the Agentic Development Kit from <kit> into this repository in copy mode.
1. Run `python <kit>/scripts/bootstrap.py . --dry-run` and show me the planned files. Write nothing yet.
2. When I confirm, run the same command without --dry-run.
3. Fill in the context/ files with what you can verify in this repository: purpose, stack, run and test commands, current branch and task. Where you can't verify something, leave it as an open question instead of guessing.
4. Run `python <kit>/scripts/validate.py --project .` and report the result and any remaining placeholders.
Don't change application code, commit, or push.
```

**Merge** (the project already has an `AGENTS.md`)

```text
Install the Agentic Development Kit from <kit> into this repository in merge mode, keeping our existing AGENTS.md.
1. Run `python <kit>/scripts/bootstrap.py . --merge-agents --dry-run` and show me the planned changes. Write nothing yet.
2. When I confirm, run it without --dry-run, then show me the AGENTS.md diff. Everything outside the agentic-development-kit block must be unchanged.
3. If our existing rules conflict with the kit's block, list each conflict and ask which one wins. Don't edit either side on your own.
4. Fill in the context/ files with what you can verify in this repository. Leave anything unverified as an open question.
5. Run `python <kit>/scripts/validate.py --project .` and report the result.
Don't change application code, commit, or push.
```

**Link** (one kit for several projects on this machine)

```text
Connect this repository to the Agentic Development Kit at <kit> in link mode. The rules stay in the kit; don't copy them here.
1. Confirm you can read <kit>/AGENTS.md. If you can't, stop and tell me.
2. Run `python <kit>/scripts/bootstrap.py . --link --dry-run` and show me the planned changes. Write nothing yet.
3. When I confirm, run it without --dry-run.
4. Fill in the context/ files with what you can verify in this repository. Leave anything unverified as an open question.
5. Run `python <kit>/scripts/validate.py --project .` and report the result.
Treat the kit as read-only. Don't change application code, commit, or push.
```

**First task after installing** (any mode)

```text
Read AGENTS.md and context/current.md, then follow the master prompt (prompts/master.md here, or in the kit for link mode).
Task: <what you want done>.
Before editing, list the files you plan to change and anything you'd have to guess.
After, show the checks you ran with their results, and the diff.
```

## After installing

1. Fill in `context/current.md`, `context/requirements.md`, `context/repositories.md` and `context/verification.md`.
2. Run `python scripts/validate.py --project /path/to/project`. It lists unfilled `[PLACEHOLDERS]`, broken links, an unreadable kit path and unbalanced block markers. Add `--strict` to fail while placeholders remain.
3. Give the agent the master prompt from `prompts/master.md` (copy and merge modes) or from the kit path (link mode) with the task.

Unfilled context is not neutral. An agent may read template text as a project fact, so the validator reports it as `INCOMPLETE`.

## Keeping the kit's checksums current

After editing the kit, run `python scripts/validate.py --write-checksums`, then `python scripts/validate.py`. Checksums ignore line-ending differences, so they match on Windows and Unix checkouts.
