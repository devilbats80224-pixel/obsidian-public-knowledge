"""Fail closed on unexpected public files and high-confidence private patterns.

This is a secondary guard, not a substitute for reviewing public content.
Never echo values or unexpected paths to CI logs.
"""
from pathlib import Path
import re
import subprocess
import sys

ALLOWED = frozenset({
    '.gitignore', 'README.md', 'PUBLIC_SCOPE.md',
    'notes/knowledge-and-evidence.md', 'notes/software-delivery.md',
    'notes/storage-and-runtime.md', 'notes/document-translation.md',
    'notes/shared-work-tools.md', 'notes/simulation-validation.md',
    'checks/validate_public.py', 'checks/test_validate_public.py',
    '.github/workflows/public-knowledge-ci.yml',
})
RULES = {
    'private-key-block': re.compile(r'-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----'),
    'secret-token': re.compile(r'\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-(?:proj-)?[A-Za-z0-9_-]{20,}|xox[baprs]-[A-Za-z0-9-]{15,})\b'),
    'credential-url': re.compile(r'https?://[^/\s:@]+:[^/\s@]+@[^\s/]+', re.I),
    'email-address': re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b'),
    'local-personal-path': re.compile(r'(?:/Users/|/home/|/Volumes/|[A-Za-z]:\\Users\\)[\w.-]+'),
    'personal-id-pattern': re.compile(r'\b[A-Z][12]\d{8}\b'),
    'phone-pattern': re.compile(r'(?<!\d)(?:\+886[- ]?9\d{2}[- ]?\d{3}[- ]?\d{3}|09\d{2}[- ]?\d{3}[- ]?\d{3})(?!\d)'),
}
MAX_BYTES = 256 * 1024


def tracked(root):
    raw = subprocess.check_output(['git', '-C', str(root), 'ls-files', '-z'])
    return [p.decode('utf-8', 'strict') for p in raw.split(b'\0') if p]


def check(root, names):
    root = Path(root).resolve()
    names = list(names)
    errors = []
    unexpected = set(names) - ALLOWED
    missing = ALLOWED - set(names)
    if unexpected:
        errors.append(f'unexpected-tracked-paths: {len(unexpected)} (names suppressed)')
    if missing:
        errors.append(f'missing-reviewed-paths: {len(missing)}')
    if len(names) != len(set(names)):
        errors.append('duplicate-tracked-paths')
    for name in sorted(set(names) & ALLOWED):
        path = root / name
        try:
            if any(p.is_symlink() for p in (path, *path.parents) if p != root and root in p.parents):
                raise ValueError('symlink')
            if not path.is_file() or not path.resolve().is_relative_to(root):
                raise ValueError('not-local-file')
            if path.stat().st_size > MAX_BYTES:
                raise ValueError('file-too-large')
            body = path.read_bytes().decode('utf-8', 'strict')
            if '\x00' in body:
                raise ValueError('binary-content')
        except (OSError, ValueError, UnicodeError):
            errors.append(f'{name}: invalid-public-text-file')
            continue
        for rule, regex in RULES.items():
            if regex.search(body):
                errors.append(f'{name}: {rule} (value suppressed)')
    return errors


def check_history(root):
    """Verify every reachable public commit, not merely the current checkout.

    Old commits may contain a subset of today's reviewed paths. For every
    path and blob, enforce the same content/byte constraints and never print
    names or captured values. A shallow checkout is not evidence of history.
    """
    root = Path(root).resolve()
    def git(*args):
        return subprocess.check_output(['git', '-C', str(root), *args], stderr=subprocess.DEVNULL)
    try:
        if git('rev-parse', '--is-shallow-repository').strip() != b'false':
            return ['history-incomplete']
        commits = git('rev-list', '--all', 'HEAD').splitlines()
        if not commits:
            return ['history-empty']
        errors, scanned = set(), set()
        for commit in commits:
            for entry in git('ls-tree', '-r', '-z', commit.decode('ascii')).split(b'\0'):
                if not entry:
                    continue
                metadata, raw_name = entry.split(b'\t', 1)
                mode, kind, oid = metadata.decode('ascii').split(' ')
                name = raw_name.decode('utf-8', 'strict')
                if name not in ALLOWED:
                    errors.add('history-unexpected-path (name suppressed)')
                if mode not in ('100644', '100755') or kind != 'blob':
                    errors.add('history-invalid-object')
                    continue
                if oid in scanned:
                    continue
                scanned.add(oid)
                if int(git('cat-file', '-s', oid)) > MAX_BYTES:
                    errors.add('history-file-too-large')
                    continue
                try:
                    body = git('cat-file', 'blob', oid).decode('utf-8', 'strict')
                    if '\x00' in body:
                        raise ValueError('binary')
                except (ValueError, UnicodeError):
                    errors.add('history-invalid-public-text')
                    continue
                for rule, regex in RULES.items():
                    if regex.search(body):
                        errors.add(f'history-{rule} (value suppressed)')
        return sorted(errors)
    except (OSError, ValueError, UnicodeError, subprocess.CalledProcessError):
        return ['history-read-failed']


def main():
    root = Path(__file__).resolve().parent.parent
    errors = check(root, tracked(root)) + check_history(root)
    if errors:
        print('PUBLIC_SCOPE_FAIL: expected only reviewed UTF-8 text without private patterns')
        for error in errors:
            print(error)
        return 1
    print(f'PUBLIC_SCOPE_PASS: {len(ALLOWED)} reviewed tracked files')
    return 0


if __name__ == '__main__':
    sys.exit(main())
