"""Synthetic regression cases, never actual private records."""
import tempfile
import unittest
from pathlib import Path
from validate_public import ALLOWED, check


class PublicScopeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ALLOWED:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('Generic public knowledge.\n', encoding='utf-8')

    def errors(self, names=ALLOWED):
        return check(self.root, names)

    def write(self, value):
        (self.root / 'notes/knowledge-and-evidence.md').write_text(value, encoding='utf-8')

    def test_reviewed_tree(self):
        self.assertEqual(self.errors(), [])

    def test_unknown_path_is_rejected_without_echo(self):
        private_name = 'personal/' + 'sensitive-name.md'
        result = self.errors(set(ALLOWED) | {private_name})
        self.assertEqual(result, ['unexpected-tracked-paths: 1 (names suppressed)'])
        self.assertNotIn(private_name, str(result))

    def test_credential_pattern_does_not_echo_value(self):
        value = 'ghp_' + 'A' * 32
        self.write(value)
        result = self.errors()
        self.assertIn('secret-token', str(result))
        self.assertNotIn(value, str(result))

    def test_private_key_block(self):
        self.write('-----BEGIN ' + 'OPENSSH ' + 'PRIVATE KEY-----')
        self.assertIn('private-key-block', str(self.errors()))

    def test_email_and_local_path(self):
        self.write('synthetic' + '@' + 'example.invalid ' + '/Us' + 'ers/' + 'fictional')
        result = str(self.errors())
        self.assertIn('email-address', result)
        self.assertIn('local-personal-path', result)
        self.assertNotIn('fictional', result)

    def test_missing_reviewed_path(self):
        self.assertEqual(self.errors(set(ALLOWED) - {'README.md'}), ['missing-reviewed-paths: 1'])

    def test_symlink_rejected(self):
        path = self.root / 'README.md'
        path.unlink()
        path.symlink_to(self.root / 'PUBLIC_SCOPE.md')
        self.assertIn('README.md: invalid-public-text-file', self.errors())

    def test_binary_file_rejected(self):
        (self.root / 'README.md').write_bytes(b'\0')
        self.assertIn('README.md: invalid-public-text-file', self.errors())


if __name__ == '__main__':
    unittest.main()
