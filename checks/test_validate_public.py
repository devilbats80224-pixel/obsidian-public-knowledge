"""Synthetic regression cases, never actual private records."""
import tempfile
import subprocess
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


class PublicHistoryTests(unittest.TestCase):
    def test_removed_private_path_and_blob_remain_rejected(self):
        from validate_public import check_history
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            def git(*args):
                return subprocess.check_output(['git', '-C', str(root), *args], stderr=subprocess.DEVNULL)
            git('init', '-q')
            git('config', 'user.name', 'Synthetic fixture')
            git('config', 'user.email', 'fixture' + '@' + 'example.invalid')
            (root / 'README.md').write_text('Generic content', encoding='utf-8')
            git('add', 'README.md'); git('commit', '-qm', 'clean')
            self.assertEqual(check_history(root), [])
            hidden_name = 'synthetic-private.md'
            (root / hidden_name).write_text('Mock private record', encoding='utf-8')
            (root / 'README.md').write_text('ghp_' + 'A' * 32, encoding='utf-8')
            git('add', '.'); git('commit', '-qm', 'bad history')
            (root / hidden_name).unlink()
            (root / 'README.md').write_text('Generic content', encoding='utf-8')
            git('add', '-A'); git('commit', '-qm', 'remove bad content')
            result = ' '.join(check_history(root))
            self.assertIn('history-unexpected-path', result)
            self.assertIn('history-secret-token', result)
            self.assertNotIn(hidden_name, result)
            self.assertNotIn('ghp_' + 'A' * 32, result)


if __name__ == '__main__':
    unittest.main()
