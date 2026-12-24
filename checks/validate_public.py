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


def main():
    root = Path(__file__).resolve().parent.parent
    errors = check(root, tracked(root))
    if errors:
        print('PUBLIC_SCOPE_FAIL: expected only reviewed UTF-8 text without private patterns')
        for error in errors:
            print(error)
        return 1
    print(f'PUBLIC_SCOPE_PASS: {len(ALLOWED)} reviewed tracked files')
    return 0


if __name__ == '__main__':
    sys.exit(main())
