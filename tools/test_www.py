"""Exercise browser routing with local Git fixtures and substituted browser providers."""
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'lib/dots'))
import www_cli as www


class Addresses(unittest.TestCase):
    def test_auto_and_forced_open(self):
        for value in ('www.example.com', 'www.example.com.', 'example.org/a?b=1&c=2#f', 'bücher.example:8443/a',
                      'HTTPS://localhost', 'https://[::1]:123/a'):
            expected = ('https://' + value[8:]) if value.lower().startswith('https://') else 'https://' + value
            for argv in ([value], ['-o', value], ['--open=' + value]):
                with self.subTest(argv=argv):
                    self.assertEqual(www.browser_url(argv), expected)

    def test_rejected_addresses_never_reach_provider_or_expose_credentials(self):
        for value in (' http://example.com', 'http://example.com', 'ftp://example.com', 'file:///etc/passwd',
                      'javascript:alert(1)', '//example.com', 'https:///x', 'https://bad\\host',
                      'https://name:secret@host.example/path', 'https://host.example:99999',
                      'https://host.example/f\n', 'https://xn--.example/', 'www.bad..example', 'www.example.com..',
                      'https://[::1]extra:123/a'):
            with self.subTest(value=value), self.assertRaises(ValueError) as failure:
                www.browser_url([value])
            self.assertNotIn('secret', str(failure.exception))
        for argv in (['--open'], ['-o', 'words', 'here'], ['--open', 'random'],
                     ['-o', '-s', 'foo'], ['--unknown']):
            with self.subTest(argv=argv), self.assertRaises(ValueError):
                www.browser_url(argv)

    def test_google_words_aliases_literal_dash_and_unicode(self):
        text = ['a random', 'ü &?', '--word']
        for flag in [None, *www.SEARCH_FLAGS]:
            argv = [flag, *text] if flag else text
            url = urlsplit(www.browser_url(argv))
            self.assertEqual((url.scheme, url.hostname, url.path), ('https', 'www.google.com', '/search'))
            self.assertEqual(parse_qs(url.query), {'q': [' '.join(text)]})
        self.assertEqual(www.browser_url(['--', '--help']), 'https://www.google.com/search?q=--help')
        self.assertEqual(www.browser_url(['--search=example.com']), 'https://www.google.com/search?q=example.com')
        self.assertEqual(www.browser_url(['--search']), www.HOME_PAGE)
        for text in ('[new] project', 'notes: random string'):
            self.assertEqual(parse_qs(urlsplit(www.browser_url([text])).query), {'q': [text]})


class Platforms(unittest.TestCase):
    def test_termux_linux_and_wsl_open_once_with_literal_url(self):
        url = "https://example.test/?q='ü'&x=$(literal)"
        for platform, tool in [('termux', 'termux-open-url'), ('linux', 'xdg-open'),
                               ('wsl', 'powershell.exe'), ('wsl', 'pwsh.exe')]:
            with self.subTest(platform=platform, tool=tool), patch('www_cli.detect', return_value={'platform': platform}), \
                    patch('www_cli.shutil.which', side_effect=lambda name: '/owned/' + name if name == tool else None), \
                    patch('www_cli.subprocess.run', return_value=subprocess.CompletedProcess([], 0)) as launched:
                self.assertEqual(www.open_url(url), 0)
                self.assertEqual(launched.call_count, 1)
                argv = launched.call_args.args[0]
                self.assertEqual(argv[0], '/owned/' + tool)
                if platform == 'wsl':
                    self.assertNotIn(url, ' '.join(argv))
                    self.assertEqual(launched.call_args.kwargs['input'], url.encode())
                    self.assertIn('[Console]::In.ReadToEnd()', argv[-1])
                else:
                    self.assertEqual(argv[1:], [url])

    def test_windows_missing_failure(self):
        with patch('www_cli.detect', return_value={'platform': 'windows'}), \
                patch.object(os, 'startfile', create=True) as launch:
            self.assertEqual(www.open_url('https://example.test'), 0)
            launch.assert_called_once_with('https://example.test')
            launch.side_effect = OSError('secret provider detail')
            with self.assertRaisesRegex(www.ToolExit, 'default browser'):
                www.open_url('https://example.test')
        with patch('www_cli.detect', return_value={'platform': 'windows'}), \
                patch.object(os, 'startfile', None, create=True):
            with self.assertRaisesRegex(www.ToolExit, 'opener is unavailable'):
                www.open_url('https://example.test')
        for platform in ('termux', 'linux', 'wsl'):
            with patch('www_cli.detect', return_value={'platform': platform}), \
                    patch('www_cli.shutil.which', return_value=None), patch('www_cli.subprocess.run') as run:
                with self.assertRaises(www.ToolExit):
                    www.open_url('https://example.test')
                run.assert_not_called()
        with patch('www_cli.detect', return_value={'platform': 'linux'}), \
                patch('www_cli.shutil.which', return_value='/owned/provider'), \
                patch('www_cli.subprocess.run', return_value=subprocess.CompletedProcess([], 17)) as launched:
            with self.assertRaisesRegex(www.ToolExit, 'exit 17'):
                www.open_url('https://example.test')
            self.assertEqual(launched.call_count, 1)


@unittest.skipIf(os.name == 'nt', 'POSIX executable fixtures')
class EntryPoints(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix='dots www ü ')
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        self.home = self.base / 'home'
        self.home.mkdir()
        self.bin = self.base / 'bin'
        self.bin.mkdir()
        self.log = self.base / 'url'
        for name in ('bash', 'readlink', 'git', 'env', 'python3'):
            target = sys.executable if name == 'python3' else shutil.which(name)
            if not target:
                self.skipTest('requires ' + name)
            (self.bin / name).symlink_to(target)
        self.env = {key: os.environ[key] for key in ('LD_PRELOAD', 'LD_LIBRARY_PATH', 'TERMUX_EXEC__SYSTEM_LINKER_EXEC') if key in os.environ}
        self.env.update(HOME=str(self.home), PATH=str(self.bin), DOTS=str(ROOT),
                        PREFIX=str(self.base/'com.termux/files/usr'), TERMUX_VERSION='fixture',
                        DOTS_COLOR='never', DOTS_ICONS='never', PYTHONDONTWRITEBYTECODE='1',
                        LC_ALL='C.UTF-8', GIT_CONFIG_NOSYSTEM='1', WWW='https://ignored.invalid',
                        XDG_CONFIG_HOME=str(self.home/'config'), XDG_STATE_HOME=str(self.home/'state'),
                        XDG_DATA_HOME=str(self.home/'data'), XDG_CACHE_HOME=str(self.home/'cache'),
                        BROWSER_LOG=str(self.log), BROWSER_ROOT=str(self.base/'checkout-observed'))
        script = self.bin/'termux-open-url'
        script.write_text('#!' + sys.executable + '\n' + 'import os, sys\n'
                          'from pathlib import Path\nassert len(sys.argv) == 2\n'
                          'Path(os.environ["BROWSER_LOG"]).write_text(sys.argv[1], encoding="utf-8")\n'
                          'Path(os.environ["BROWSER_ROOT"]).write_text(os.environ["DOTS"], encoding="utf-8")\n')
        script.chmod(0o700)
        self.cwd = self.home

    def call(self, argv):
        return subprocess.run(argv, cwd=self.cwd, env=self.env, capture_output=True, timeout=15)

    def browser(self, argv, url):
        self.log.unlink(missing_ok=True)
        result = self.call(argv)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b'', b''))
        self.assertEqual(self.log.read_text(encoding='utf-8'), url)

    def git(self, *argv):
        result = self.call(['git', *argv])
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.decode().strip()

    def test_roots_native_bridge_and_help_do_not_contact_browser(self):
        link = self.base/'standalone'
        link.symlink_to(os.path.relpath(ROOT/'scripts/www', self.base))
        words = ['literal ü', '&', '"quotes"']
        expected = www.search_url(words)
        for command in ([str(link)], [str(ROOT/'bin/dots'), 'www']):
            self.browser([*command, *words], expected)
            for flag in ('-h', '--help'):
                self.log.unlink(missing_ok=True)
                result = self.call([*command, flag])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(b'--open', result.stdout)
                self.assertFalse(self.log.exists())
        checkout = self.base / 'bookmarks owner'
        checkout.mkdir()
        self.env['DOTS'] = str(checkout)
        for command in (ROOT/'scripts/www', link):
            self.browser([str(command), *words], expected)
            self.assertEqual((self.base/'checkout-observed').read_text(encoding='utf-8'), str(checkout))
        self.env['DOTS'] = str(ROOT)
        for controller in ('cli', 'utility'):
            args = base64.b64encode(json.dumps(['www', *words]).encode()).decode()
            self.browser([sys.executable, '-B', str(ROOT/'lib/dots/native.py'), controller, args], expected)

    def test_edit_and_custom_icon_through_public_frontends(self):
        checkout = self.base / 'bookmark checkout'
        scripts = checkout / 'bin'
        scripts.mkdir(parents=True)
        profile = checkout / 'profiles/termux'
        profile.mkdir(parents=True)
        (profile / 'profile.json').write_text('{"schema":1,"id":"termux"}', encoding='utf-8')
        (checkout / 'lib').symlink_to(ROOT / 'lib', target_is_directory=True)
        for source in ('dots-www', 'dots-www-bookmarks', 'dots-www-bookmarks-edit'):
            shutil.copy2(ROOT / 'bin' / source, scripts / source)
        self.env.update(DOTS=str(checkout), DOTS_PROFILE_CHECKOUT=str(checkout))
        catalog = checkout / 'bookmarks.json'

        def invoke(frontend, words):
            if frontend in ('cli', 'utility'):
                encoded = base64.b64encode(json.dumps(['www', 'bookmarks', *words]).encode()).decode()
                command = [sys.executable, '-B', str(ROOT / 'lib/dots/native.py'), frontend, encoded]
            elif frontend == 'dots':
                command = [str(ROOT / 'bin/dots'), 'www', 'bookmarks', *words]
            else:
                command = [str(ROOT / 'scripts/www'), 'bookmarks', *words]
            return self.call(command)

        for frontend in ('standalone', 'dots', 'cli', 'utility'):
            with self.subTest(frontend=frontend):
                catalog.write_text('{"schema":1,"bookmarks":[]}\n', encoding='utf-8')
                help_result = invoke(frontend, ['edit', '--help'])
                self.assertEqual(help_result.returncode, 0, help_result.stderr)
                for option in (b'--url', b'--name', b'--icon'):
                    self.assertIn(option, help_result.stdout)
                result = invoke(frontend, ['--global', '--add', 'example.org', '--name', 'Read me', '--icon', '󰊤'])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(catalog.read_bytes())['bookmarks'],
                                 [{'name': 'Read me', 'url': 'https://example.org', 'icon': '󰊤'}])
                before = catalog.read_bytes()
                bad = invoke(frontend, ['edit', 'Read me', '--global', '--url', 'http://bad.example'])
                self.assertNotEqual(bad.returncode, 0)
                self.assertEqual(catalog.read_bytes(), before)
                result = invoke(frontend, ['--global', 'edit', 'Read me', '--url', 'docs.example.org',
                                           '--name=--help', '--icon='])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(catalog.read_bytes())['bookmarks'],
                                 [{'name': '--help', 'url': 'https://docs.example.org'}])
                result = invoke(frontend, ['--global', '--edit=--help', '--name=', '--icon=★'])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(catalog.read_bytes())['bookmarks'],
                                 [{'url': 'https://docs.example.org', 'icon': '★'}])
                self.assertIn(b'dots files undo ', result.stdout)
                self.assertFalse(self.log.exists())

    def test_current_repository_selection_zero_args_and_unsafe_remote(self):
        command = [str(ROOT/'scripts/www')]
        self.browser(command, www.HOME_PAGE)
        self.git('init', '--quiet', '-b', 'main')
        child = self.home/'sub dir'
        child.mkdir()
        self.cwd = child
        self.browser(command, www.HOME_PAGE)
        self.git('remote', 'add', 'zlast', 'git@example.test:owner/z.git')
        self.browser(command, 'https://example.test/owner/z')
        self.git('remote', 'add', 'afirst', 'https://example.test/owner/a.git/')
        self.browser(command, 'https://example.test/owner/a')
        self.git('config', 'branch.main.remote', 'zlast')
        self.browser(command, 'https://example.test/owner/z')
        self.git('remote', 'add', 'origin', 'ssh://user@[::1]:2222/team/repo.git')
        self.browser(command, 'https://[::1]/team/repo')
        self.git('remote', 'set-url', 'origin', 'http://user:secret@example.test/repo.git')
        self.log.unlink()
        result = self.call(command)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(b'secret', result.stderr)
        self.assertFalse(self.log.exists())
        (self.bin/'git').unlink()
        self.browser(command, www.HOME_PAGE)


if __name__ == '__main__':
    unittest.main()
