"""Validate the kit, or a project that has installed it.

  python scripts/validate.py                    check this kit's structure, links and checksums
  python scripts/validate.py --write-checksums  regenerate SHA256SUMS after editing the kit
  python scripts/validate.py --project PATH     check an installed project for unfilled placeholders,
                                                broken links and an unreadable kit pointer
                                                (--strict also fails on unfilled placeholders)

No scans, network access or secret detection. A pass is a structural check, not a security clearance.
"""
import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

START = '<!-- agentic-development-kit:start -->'
END = '<!-- agentic-development-kit:end -->'
PLACEHOLDER = re.compile(r'\[[A-Z][^\]\n]+\](?!\()')
LOCAL_PATH = re.compile(r'`((?:[A-Za-z]:)?/[^`\n]+)`')


def broken_links(root, path):
    errors = []
    for link in re.findall(r'\]\(([^)]+)\)', path.read_text(encoding='utf-8')):
        if re.match(r'^(?:[a-z]+:|#)', link, re.I):
            continue
        link = link.split('#')[0].strip('<>')
        if link and not (path.parent / link).exists():
            errors.append('Broken reference in %s: %s' % (path.relative_to(root).as_posix(), link))
    return errors


def checksum_files(root):
    skip = {'SHA256SUMS'}
    return sorted(p for p in root.rglob('*')
                  if p.is_file() and '.git' not in p.relative_to(root).parts
                  and '__pycache__' not in p.relative_to(root).parts
                  and p.suffix != '.pyc' and p.relative_to(root).as_posix() not in skip)


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def write_checksums(root):
    lines = ['%s  %s' % (digest(p), p.relative_to(root).as_posix()) for p in checksum_files(root)]
    (root / 'SHA256SUMS').write_bytes(('\n'.join(lines) + '\n').encode('utf-8'))
    return len(lines)


def check_checksums(root):
    path = root / 'SHA256SUMS'
    if not path.exists():
        return ['Missing SHA256SUMS']
    recorded = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        if line.strip():
            value, name = line.split('  ', 1)
            recorded[name.strip()] = value
    actual = {p.relative_to(root).as_posix(): p for p in checksum_files(root)}
    errors = []
    for name in sorted(set(recorded) | set(actual)):
        if name not in actual:
            errors.append('SHA256SUMS lists a missing file: ' + name)
        elif name not in recorded:
            errors.append('File not in SHA256SUMS: ' + name)
        elif digest(actual[name]) != recorded[name]:
            errors.append('Checksum mismatch: %s (run --write-checksums after intended edits)' % name)
    return errors


def validate(root):
    errors = []
    required = ['README.md', 'AGENTS.md', '.gitignore', 'SHA256SUMS', 'prompts/master.md',
                'context/README.md', 'context/current.md', 'standards/security-reporting.md',
                'templates/findings.csv', 'templates/test-results.csv', 'templates/asvs-matrix.csv',
                'templates/scope.json', 'scripts/bootstrap.py', 'docs/publication.md',
                'docs/agent-roles.md', 'docs/using-the-kit.md']
    for name in required:
        if not (root / name).is_file():
            errors.append('Missing ' + name)
    markdown = list(root.rglob('*.md'))
    for path in markdown:
        if '.git' in path.relative_to(root).parts:
            continue
        text = path.read_text(encoding='utf-8')
        if '�' in text:
            errors.append('Invalid text encoding: ' + path.relative_to(root).as_posix())
        errors += broken_links(root, path)
    for name, primary in [('findings.csv', 'finding_id'), ('test-results.csv', 'case_id'),
                          ('asvs-matrix.csv', 'requirement_id')]:
        path = root / 'templates' / name
        if not path.exists():
            continue
        with path.open(newline='', encoding='utf-8') as stream:
            reader = csv.DictReader(stream)
            rows = list(reader)
            headers = reader.fieldnames or []
        if primary not in headers or len(headers) != len(set(headers)):
            errors.append('Invalid schema: ' + name)
        ids = [r.get(primary) for r in rows]
        if len(ids) != len(set(ids)) or any(not i for i in ids):
            errors.append('Missing/duplicate IDs: ' + name)
    scope_path = root / 'templates/scope.json'
    if scope_path.exists():
        scope = json.loads(scope_path.read_text(encoding='utf-8'))
        if scope.get('targets') or scope.get('allowed_actions') or scope.get('automatic_remediation'):
            errors.append('Public starter scope must have no live targets or authorized actions.')
    ignore = (root / '.gitignore').read_text(encoding='utf-8') if (root / '.gitignore').exists() else ''
    for token in ('evidence/', 'raw/', 'credentials/', 'keys/', '.env', '*.pem'):
        if token not in ignore:
            errors.append('Missing restricted-output ignore: ' + token)
    errors += check_checksums(root)
    return {'result': 'FAIL' if errors else 'PASS', 'markdown_files': len(markdown), 'csv_schemas': 3,
            'scope': 'Structure, local references, checksums and blank starter scope only', 'errors': errors}


def validate_project(root):
    errors, warnings, unfilled = [], [], {}
    agents = root / 'AGENTS.md'
    if not agents.is_file():
        errors.append('Missing AGENTS.md')
    for name in ('context/README.md', 'context/current.md'):
        if not (root / name).is_file():
            errors.append('Missing ' + name)
    if not (root / 'CLAUDE.md').is_file():
        warnings.append('No CLAUDE.md. Claude Code will not load AGENTS.md without a CLAUDE.md that contains @AGENTS.md.')
    candidates = [root / 'AGENTS.md', root / 'CLAUDE.md'] + sorted((root / 'context').rglob('*.md'))
    for path in candidates:
        if not path.is_file():
            continue
        text = path.read_text(encoding='utf-8')
        name = path.relative_to(root).as_posix()
        errors += broken_links(root, path)
        if text.count(START) != text.count(END):
            errors.append('Unbalanced kit block markers in ' + name)
        count = len(PLACEHOLDER.findall(text))
        if count:
            unfilled[name] = count
        if START in text and END in text:
            for match in LOCAL_PATH.findall(text[text.find(START):text.find(END)]):
                if not Path(match).exists():
                    errors.append('Kit path in %s is not readable from this machine: %s' % (name, match))
    if unfilled:
        warnings.append('Unfilled placeholders: agents would treat template text as project facts.')
    result = 'FAIL' if errors else ('INCOMPLETE' if unfilled else 'PASS')
    return {'result': result, 'project': root.as_posix(), 'unfilled_placeholders': unfilled,
            'errors': errors, 'warnings': warnings}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--project', type=Path)
    parser.add_argument('--strict', action='store_true')
    parser.add_argument('--write-checksums', action='store_true')
    args = parser.parse_args()
    kit = Path(__file__).resolve().parents[1]
    if args.write_checksums:
        print(json.dumps({'checksums_written': write_checksums(kit)}))
        return 0
    result = validate_project(args.project.expanduser().resolve()) if args.project else validate(kit)
    print(json.dumps(result, indent=2))
    failed = result['result'] == 'FAIL' or (args.strict and result['result'] == 'INCOMPLETE')
    return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
