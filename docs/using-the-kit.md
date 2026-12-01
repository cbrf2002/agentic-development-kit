# Using the kit in another project

The kit does not have to sit inside the project it helps with. Choose how the project gets the rules.

| Mode | Command | Where rules live | Use when |
| --- | --- | --- | --- |
| Copy | `python scripts/bootstrap.py /path/to/project` | Copied into the project | The project should carry its own rules and share them with the team |
| Merge | `python scripts/bootstrap.py /path/to/project --merge-agents` | Copied, plus a marked block added to an existing `AGENTS.md` | The project already has an `AGENTS.md` you want to keep |
| Link | `python scripts/bootstrap.py /path/to/project --link` | Stay in the kit; the project gets a pointer block | One kit serves several projects on your machine |

Add `--dry-run` to see the changes first. Add `--profile security` to include the security-assessment prompts, standards and templates. The default `core` profile leaves them out.

## What each mode changes

- **Existing files are never overwritten.** `AGENTS.md` is edited only with `--merge-agents` or `--link`, and only inside a block marked `agentic-development-kit:start` and `agentic-development-kit:end`. Running the command again refreshes that block and leaves the rest of the file alone.
- **`CLAUDE.md`** is created with the single line `@AGENTS.md` so Claude Code loads the rules. An existing `CLAUDE.md` is left alone, and the command reports if it does not import `AGENTS.md`. Other agents that read `AGENTS.md` need no extra file.
- **Link mode** creates only the project's own `context/` files. The pointer block holds the absolute path to the kit. Rules in the kit that mention `context/` refer to the project, not the kit.

## Link mode limits

- The path is specific to one machine, so a teammate or CI job needs the kit at the same place or their own copy of the pointer. Do not publish the path. Use copy mode for a repository that others will clone.
- The agent must be allowed to read the kit directory. For Claude Code, add the kit directory to the session. If the read fails, the pointer tells the agent to say so rather than guess.
- Agents treat the kit as read-only reference. Project facts, evidence and decisions belong in the project.

## After installing

1. Fill in `context/current.md`, `context/requirements.md`, `context/repositories.md` and `context/verification.md`.
2. Run `python scripts/validate.py --project /path/to/project`. It lists unfilled `[PLACEHOLDERS]`, broken links, an unreadable kit path and unbalanced block markers. Add `--strict` to fail while placeholders remain.
3. Give the agent the master prompt from `prompts/master.md` (copy and merge modes) or from the kit path (link mode) with the task.

Unfilled context is not neutral. An agent may read template text as a project fact, so the validator reports it as `INCOMPLETE`.

## Keeping the kit's checksums current

After editing the kit, run `python scripts/validate.py --write-checksums`, then `python scripts/validate.py`. Checksums ignore line-ending differences, so they match on Windows and Unix checkouts.
