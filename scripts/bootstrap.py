"""Install the kit into a selected project directory.

Modes
  copy (default)  Copy missing instruction, context, prompt, standard and template files.
  --link          Keep rules, prompts and standards in the kit. Create only the project's own
                  context files and a pointer block that tells agents where the kit lives.

Existing files are never overwritten. AGENTS.md is only edited with --merge-agents (copy mode)
or --link, and only inside a marked block. Nothing is executed, scanned or initialized.
"""
import argparse
import json
import re
from pathlib import Path

START = '<!-- agentic-development-kit:start -->'
END = '<!-- agentic-development-kit:end -->'
BLOCK = re.compile(re.escape(START) + r'.*?' + re.escape(END), re.S)

SECURITY = {
    'prompts/security-assessment.md', 'prompts/report-finalization.md',
    'standards/security-reporting.md', 'templates/asvs-matrix.csv', 'templates/findings.csv',
    'templates/scope.json', 'templates/security-report.md', 'templates/test-results.csv',
}


def eol_of(text):
    return '\r\n' if '\r\n' in text else '\n'


def read(path):
    return path.read_bytes().decode('utf-8')


def write(path, text, nl):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace('\r\n', '\n').replace('\n', nl).encode('utf-8'))


def rules_block(source):
    """The kit's AGENTS.md as a block that can live inside another project's AGENTS.md."""
    body = read(source / 'AGENTS.md').replace('\r\n', '\n').strip().split('\n')
    lines = ['## Agentic development kit rules']
    for line in body[1:]:
        lines.append('#' + line if line.startswith('#') else line)
    return START + '\n' + '\n'.join(lines).strip() + '\n' + END


def pointer_block(kit):
    base = kit.as_posix()
    return '\n'.join([
        START,
        '## Shared agent rules (Agentic Development Kit)',
        '',
        'Before editing, read these files. They live in a read-only kit outside this repository:',
        '',
        '- Rules: `%s/AGENTS.md`' % base,
        '- Task brief: `%s/prompts/master.md`' % base,
        '- Standards: `%s/standards/code-quality.md` and `%s/standards/evidence.md`' % (base, base),
        '',
        "Paths such as `context/` in the kit's rules refer to this repository, not the kit. "
        'Project facts live in `context/`. Never write into the kit. If the kit path is unreadable, '
        'say so, keep following this file and do not guess what the kit says.',
        '',
        'This path is specific to one machine. Do not publish it.',
        END,
    ])


def apply_block(target, block):
    """Append or refresh the marked block. Returns the action taken."""
    path = target / 'AGENTS.md'
    if not path.exists():
        return 'created', block + '\n', '\n'
    text = read(path)
    nl = eol_of(text)
    block = block.replace('\n', nl)
    if BLOCK.search(text):
        new = BLOCK.sub(lambda _: block, text, count=1)
        return ('unchanged' if new == text else 'updated'), new, nl
    return 'appended', text.rstrip('\r\n') + nl + nl + block + nl, nl


def plan_files(source, link, profile):
    names = sorted(p.relative_to(source).as_posix() for p in (source / 'context').rglob('*') if p.is_file())
    if link:
        return names
    names.append('docs/agent-roles.md')
    for folder in ('standards', 'prompts', 'templates'):
        names += sorted(p.relative_to(source).as_posix() for p in (source / folder).rglob('*') if p.is_file())
    return [n for n in names if profile == 'security' or n not in SECURITY]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('project', type=Path)
    parser.add_argument('--dry-run', action='store_true', help='report changes without writing')
    parser.add_argument('--link', action='store_true', help='keep rules in the kit; add a pointer block')
    parser.add_argument('--merge-agents', action='store_true',
                        help='add the kit rules to an existing AGENTS.md inside a marked block')
    parser.add_argument('--profile', choices=('core', 'security'), default='core',
                        help='core omits security-assessment material (default); security includes it')
    parser.add_argument('--no-claude-md', action='store_true', help='do not create CLAUDE.md')
    args = parser.parse_args()

    source = Path(__file__).resolve().parents[1]
    target = args.project.expanduser().resolve()
    if target == source:
        raise SystemExit('Refusing to install the kit into itself.')
    if not target.is_dir():
        raise SystemExit('Project directory does not exist: %s' % target)

    created, skipped, notes = [], [], []
    for name in plan_files(source, args.link, args.profile):
        dest = target / name
        if not dest.resolve().is_relative_to(target):
            raise SystemExit('Refusing a destination outside the selected project.')
        if dest.exists():
            skipped.append(name)
            continue
        if not args.dry_run:
            dest.parent.mkdir(parents=True, exist_ok=True)
            try:
                with dest.open('xb') as stream:
                    stream.write((source / name).read_bytes())
            except FileExistsError:
                skipped.append(name)
                continue
        created.append(name)

    agents = target / 'AGENTS.md'
    if args.link or args.merge_agents:
        action, text, nl = apply_block(target, pointer_block(source) if args.link else rules_block(source))
    elif not agents.exists():
        action, text, nl = 'created', read(source / 'AGENTS.md'), '\n'
    else:
        action = text = nl = None
    if action in ('created', 'appended', 'updated'):
        if not args.dry_run:
            write(agents, text, nl)
    elif action is None:
        action = 'preserved'
        marked = START in read(agents)
        notes.append('Existing AGENTS.md was not changed' + (' (kit block already present).' if marked else
                     ' and does not include the kit rules. Re-run with --merge-agents to add them in a marked block.'))

    claude = target / 'CLAUDE.md'
    if args.no_claude_md:
        claude_action = 'skipped'
    elif claude.exists():
        claude_action = 'preserved'
        if '@AGENTS.md' not in read(claude):
            notes.append('CLAUDE.md exists and does not import AGENTS.md. Add a line containing @AGENTS.md so Claude Code loads the rules.')
    else:
        claude_action = 'created'
        if not args.dry_run:
            write(claude, '@AGENTS.md\n', '\n')

    if args.link:
        notes.append('Pointer uses this machine path to the kit. The agent needs read access to it '
                     '(for Claude Code, add the kit directory to the session). Do not publish the path.')
    notes.append('Context and prompt files contain [PLACEHOLDERS]. Fill them in, then run: '
                 'python %s --project %s' % ((source / 'scripts' / 'validate.py').as_posix(), target.as_posix()))

    print(json.dumps({
        'dry_run': args.dry_run, 'mode': 'link' if args.link else 'copy', 'profile': args.profile,
        'created_or_planned': created, 'existing_preserved': skipped,
        'agents_md': action, 'claude_md': claude_action, 'notes': notes,
    }, indent=2))


if __name__ == '__main__':
    main()
