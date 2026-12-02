#!/usr/bin/env python3
"""Bookmark CLI and publication tests in disposable checkout and state directories."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'lib/dots'))
import www_bookmarks as bookmarks
from www_cli import normalize_url


class Bookmarks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='www bookmarks ')
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / 'checkout'
        self.profile = self.root / 'profiles' / 'linux' / 'distros' / 'fixture'
        self.profile.mkdir(parents=True)
        (self.profile / 'profile.json').write_text('{"schema":1,"id":"linux/fixture"}')
        home = self.base / 'home'
        home.mkdir()
        environment = patch.dict(os.environ, dict(
            HOME=str(home), USERPROFILE=str(home), XDG_STATE_HOME=str(home/'state'),
            XDG_CONFIG_HOME=str(home/'config'), XDG_CACHE_HOME=str(home/'cache'),
            LOCALAPPDATA=str(home/'local'), APPDATA=str(home/'app'), PATH=os.defpath,
            TERM='dumb', DOTS=str(self.root), PROFILE=str(home/'powershell-profile.ps1'),
        ), clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        platform = patch('profiles.detect', return_value={'platform': 'linux', 'distro': 'fixture'})
        platform.start()
        self.addCleanup(platform.stop)
        self.browser = Mock(return_value=0)
        self.url = 'https://example.com/資料?x=a%26b'

    def run_cli(self, *args):
        output = io.StringIO()
        with redirect_stdout(output):
            code = bookmarks.main(args, open_url=self.browser, normalize_url=normalize_url)
        return code, output.getvalue()

    def test_default_save_unicode_idempotence_url_open_and_remove(self):
        name = 'Two words 雪 $(test)'
        code, output = self.run_cli('--add', self.url, '--name', name)
        self.assertEqual(code, 0)
        self.assertIn('dots files undo ', output)
        target = self.root / 'bookmarks.json'
        self.assertEqual(json.loads(target.read_bytes()),
                         {'schema': 1, 'bookmarks': [{'url': self.url, 'name': name}]})
        self.assertFalse((self.profile / 'bookmarks.json').exists())
        with patch.object(bookmarks.Store, 'apply', side_effect=AssertionError('redundant transaction')):
            self.assertIn('unchanged', self.run_cli('--save', self.url, '--name', name)[1])
        self.run_cli('-o', name)
        self.browser.assert_called_once_with(self.url)
        before_removal = target.read_bytes()
        _, output = self.run_cli('--remove', self.url.removeprefix('https://'))
        self.assertEqual(json.loads(target.read_bytes())['bookmarks'], [])
        store = bookmarks.Store(bookmarks.state_root())
        transaction = output.split('dots files undo ')[1].strip()
        operations, guards, catalogs = store.inverse(transaction)
        store.apply('undo', operations, guards, catalogs=catalogs)
        self.assertEqual(target.read_bytes(), before_removal)
        self.browser.assert_called_once()

    def test_scope_ambiguity_and_no_overwrites(self):
        other = 'https://fixture.example'
        self.run_cli('-a', self.url, '--name', 'docs')
        for args in (('-a', self.url, '--name', 'other'), ('-a', other, '--name', 'docs')):
            with self.assertRaisesRegex(ValueError, 'already exists'):
                self.run_cli(*args)
        self.run_cli('-a', other, '--name', 'docs', '--profile')
        for flag in ('--open', '--remove'):
            with self.assertRaisesRegex(ValueError, 'both scopes'):
                self.run_cli(flag, 'docs')
        self.assertCountEqual(bookmarks.candidates(self.root),
                              [('docs', self.url, 'global'), ('docs', other, 'profile')])
        self.run_cli('--profile', '--open', 'docs')
        self.browser.assert_called_once_with(other)
        self.run_cli('--global', '-r', 'docs')
        self.assertEqual(bookmarks.candidates(self.root), (('docs', other, 'profile'),))

    def test_completed_leading_dash_names_open_and_remove_literally(self):
        for label in ('-draft', '--my label'):
            self.run_cli('--add', self.url, '--name', label)
            self.run_cli('--open', label)
            self.browser.assert_called_once_with(self.url)
            self.run_cli('-r', label)
            self.browser.reset_mock()
        self.run_cli('--add', self.url, '--name=--help')
        with self.assertRaises(SystemExit) as error, redirect_stderr(io.StringIO()):
            self.run_cli('--open', '--help')
        self.assertEqual(error.exception.code, 2)
        self.browser.assert_not_called()
        self.run_cli('--open=--help')
        self.browser.assert_called_once_with(self.url)
        self.run_cli('--remove=--help')
        self.assertFalse(bookmarks.candidates(self.root))

    def test_empty_listing_and_help_have_no_effects(self):
        sentinel = dict((p, p.read_bytes()) for p in self.root.rglob('*') if p.is_file())
        self.assertIn('No matching choices', self.run_cli()[1])
        with self.assertRaises(SystemExit) as help_exit, redirect_stdout(io.StringIO()) as out:
            bookmarks.main(['-h'], open_url=self.browser, normalize_url=normalize_url)
        self.assertEqual(help_exit.exception.code, 0)
        for flag in ('--name', '--profile', '--popup', '--inline', '--save', '--remove'):
            self.assertIn(flag, out.getvalue())
        for args in (('--open', 'x', '--inline'), ('--global', '--profile'), ('--name', 'unowned')):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                self.run_cli(*args)
        self.assertEqual(sentinel, {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()})
        self.assertFalse((self.base/'home/state').exists())
        self.browser.assert_not_called()

    def test_stale_snapshot_blocks_a_write(self):
        catalog = bookmarks.Catalog(self.root, 'global', normalize_url, guarded=True)
        self.run_cli('--add', self.url)
        with self.assertRaisesRegex(ValueError, 'changed after preview'):
            catalog.save('global', bookmarks.Bookmark('https://other.example'))
        self.assertEqual(bookmarks.candidates(self.root), (('', self.url, 'global'),))

    def test_invalid_files_and_links_cannot_be_replaced(self):
        target = self.root / 'bookmarks.json'
        for malformed in (b'{', b'{"schema":2,"bookmarks":[]}', b'{"schema":1,"bookmarks":[],"bookmarks":[]}',
                          b'{"schema":1,"bookmarks":[{"url":"http://example.com"}]}'):
            target.write_bytes(malformed)
            with self.assertRaises(ValueError):
                self.run_cli('--add', self.url)
            self.assertEqual(target.read_bytes(), malformed)
        if os.name != 'nt':
            external = self.base / 'external'
            target.rename(external)
            target.symlink_to(external)
            with self.assertRaises(ValueError):
                self.run_cli('--add', self.url)
            self.assertTrue(target.is_symlink())
            self.assertEqual(external.read_bytes(), malformed)
        self.assertFalse((self.base/'home/state').exists())

    def test_picker_uses_exact_scope_and_closes_before_browser(self):
        self.run_cli('--add', self.url, '--name', 'docs')
        self.run_cli('--profile', '--add', 'fixture.example', '--name', 'docs')

        def select(menu, **kwargs):
            self.assertEqual(kwargs['mode'], 'browse')
            self.assertIsNone(kwargs['context'])
            self.assertEqual([e.id for e in menu.entries], ['global:docs', 'profile:docs'])
            self.assertIn(self.url, menu.entries[0].description)
            self.browser.assert_not_called()
            return menu.entries[1]

        with patch.dict(os.environ, TMUX='unrelated'), patch.object(bookmarks, 'choose', side_effect=select):
            self.run_cli('--pick', '--inline')
        self.browser.assert_called_once_with('https://fixture.example')
        self.browser.reset_mock()
        with patch.object(bookmarks, 'choose', side_effect=bookmarks.SelectionEnded(130)):
            self.assertEqual(self.run_cli('--inline')[0], 130)
        self.browser.assert_not_called()

    def test_missing_fzf_lists_without_launch(self):
        self.run_cli('--global', '--add', self.url)
        self.run_cli('--global', '--add', 'docs.example.org', '--name', 'My Docs')
        plain = self.run_cli()[1]
        with patch('shutil.which', return_value=None), patch('menus.terminal', return_value=True), \
                redirect_stderr(io.StringIO()) as errors:
            code, result = self.run_cli('--inline')
        self.assertEqual(code, 0)
        self.assertIn('FZF unavailable', errors.getvalue())
        self.assertEqual(plain, result)
        self.assertEqual(result.count(self.url), 1)
        self.assertEqual(result.count('My Docs'), 1)
        self.assertEqual(result.count('https://docs.example.org'), 1)
        self.assertNotIn('[global:', result)
        self.browser.assert_not_called()

    def test_listing_selects_icons_from_urls_and_keeps_literal_catalog_values(self):
        defaults = self.root / 'default'
        defaults.mkdir()
        shutil.copyfile(ROOT/'default/config.json', defaults/'config.json')
        cases = (
            ('Source', 'https://GitHub.com/dots/dots', '󰊤'),
            ('Mixed case path', 'https://example.org/from-GiThUb/docs', '󰊤'),
            ('Provider priority', 'https://www.youtube.com/watch?ref=GiThUb', '󰊤'),
            ('GitLab', 'https://about.gitlab.com/releases', ''),
            ('Bitbucket', 'https://bitbucket.org/example/repo', ''),
            ('Videos', 'https://www.youtube.com/watch?v=123', ''),
            ('Short video', 'https://youtu.be/123', ''),
            ('Wiki', 'https://de.wikipedia.org/wiki/Buch', ''),
            ('Questions', 'https://meta.stackoverflow.com/questions', ''),
            ('Community', 'https://www.reddit.com/r/learnpython', ''),
            ('Termux', 'https://termux.com', ''),
            ('Packages', 'https://packages.termux.dev.:8443/main/', ''),
            ('GitHub in name only', 'https://example.org/wiki', '󰖟'),
            ('Lookalike', 'https://youtube.com.example.org/gitlab.com', '󰖟'),
            ('', 'https://example.org/unnamed#GiThUb', '󰊤'),
        )
        entries = [{'url': url, **({'name': name} if name else {})} for name, url, _ in cases]
        catalog = self.root / 'bookmarks.json'
        before = json.dumps({'schema': 1, 'bookmarks': entries}).encode()
        catalog.write_bytes(before)
        glyphs = {glyph for _, _, glyph in cases}
        with patch.dict(os.environ, DOTS_COLOR='never', COLUMNS='180'):
            for policy in ('always', 'never', 'auto'):
                with self.subTest(policy=policy), patch.dict(os.environ, DOTS_ICONS=policy):
                    output = self.run_cli()[1]
                    self.assertNotIn('\x1b', output)
                    for name, url, expected in cases:
                        line, = (line for line in output.splitlines() if url in line)
                        self.assertIn(name, line)
                        self.assertEqual({g for g in glyphs if g in line}, {expected} if policy == 'always' else set())
        self.assertEqual(catalog.read_bytes(), before)
        self.assertCountEqual(bookmarks.candidates(self.root), [(name, url, 'global') for name, url, _ in cases])
        self.run_cli('--open', 'Provider priority')
        self.browser.assert_called_once_with(cases[2][1])

    def test_url_receipt_and_listing_honor_profile_icon_override(self):
        (self.profile/'config.json').write_text(json.dumps({
            'schema': 2, 'icons': {'www': {'github': '★', 'bookmark': '☂'}},
        }), encoding='utf-8')
        url = 'https://example.org/雪?source=GITHUB&tag=x%20y'
        with patch.dict(os.environ, DOTS_ICONS='always', DOTS_COLOR='never', COLUMNS='180'):
            for args, status in ((['--add', url, '--name', 'Fixture'], 'Bookmark saved'),
                                 (['--add', url, '--name', 'Fixture'], 'Bookmark unchanged'),
                                 (['--remove', 'Fixture'], 'Bookmark removed')):
                with self.subTest(status=status):
                    output = self.run_cli(*args)[1]
                    self.assertIn(status, output)
                    line, = (line for line in output.splitlines() if url in line)
                    self.assertIn('★', line)
                    self.assertNotIn('󰊤', output)
                    if args[0] == '--add':
                        self.assertIn('★', self.run_cli()[1])
                        self.assertEqual(json.loads((self.root/'bookmarks.json').read_bytes())['bookmarks'],
                                         [{'name': 'Fixture', 'url': url}])
            generic = 'https://example.org/unknown'
            self.assertIn('☂', self.run_cli('--add', generic)[1])
            with patch.dict(os.environ, DOTS_ICONS='never'):
                self.assertNotIn('☂', self.run_cli()[1])
                removed = self.run_cli('--remove', generic)[1]
                self.assertIn(generic, removed)
                self.assertNotIn('☂', removed)
        self.browser.assert_not_called()

    def test_empty_site_icon_has_exact_undecorated_listing_and_receipt(self):
        (self.profile/'config.json').write_text(json.dumps({
            'schema': 2, 'icons': {'www': {'youtube': ''}},
        }), encoding='utf-8')
        url = 'https://youtu.be/abcd'
        self.run_cli('--add', url, '--name', 'Clip')
        for policy in ('auto', 'never', 'always'):
            with self.subTest(policy=policy), patch.dict(os.environ, DOTS_ICONS=policy, DOTS_COLOR='never'):
                self.assertEqual(self.run_cli()[1], 'Bookmarks\n Clip · global · ' + url + '\n')
                self.assertEqual(self.run_cli('--add', url, '--name', 'Clip')[1],
                                 'Bookmark unchanged\n    Scope      global\n    Name       Clip\n'
                                 '    URL        ' + url + '\n')

    def test_edit_preserves_older_rows_and_order_with_exact_undo_and_noop(self):
        target = self.root / 'bookmarks.json'
        original = {'schema': 1, 'bookmarks': [{'url': self.url, 'name': 'Docs'}, {'url': 'https://other.example'}]}
        target.write_bytes(json.dumps(original, ensure_ascii=True).encode())
        before = target.read_bytes()
        _, output = self.run_cli('edit', '--global', 'Docs', '--url', 'new.example', '--icon', '󰊤')
        rows = json.loads(target.read_bytes())['bookmarks']
        self.assertEqual(rows, [{'url': 'https://new.example', 'name': 'Docs', 'icon': '󰊤'}, original['bookmarks'][1]])
        updated = target.read_bytes()
        self.assertIn('Bookmark updated', output)
        self.assertIn(('Docs', 'https://new.example', 'global', '󰊤'), bookmarks.candidates(self.root, include_icons=True))
        with patch.object(bookmarks.Store, 'apply', side_effect=AssertionError('redundant transaction')):
            self.assertIn('Bookmark unchanged', self.run_cli('--global', '-e', 'Docs', '--icon', '󰊤')[1])
        self.assertEqual(target.read_bytes(), updated)
        store = bookmarks.Store(bookmarks.state_root())
        operations, guards, catalogs = store.inverse(output.split('dots files undo ')[1].strip())
        store.apply('undo', operations, guards, catalogs=catalogs)
        self.assertEqual(target.read_bytes(), before)
        self.browser.assert_not_called()

    def test_custom_icon_beats_site_preference_and_reset_restores_it(self):
        url = 'https://docs.example/GiTHuB'
        (self.profile/'config.json').write_text(json.dumps({'schema':2,'icons':{'www':{'github':'★'}}}))
        with patch.dict(os.environ, DOTS_ICONS='always', DOTS_COLOR='never', COLUMNS='180'):
            code, output = self.run_cli('--add', url, '--name=--help', '--icon=')
            self.assertEqual(code, 0)
            for text in (self.run_cli()[1], output):
                self.assertIn('', text)
                self.assertNotIn('★', text)
            with patch.dict(os.environ, DOTS_ICONS='never'):
                text = self.run_cli('--edit=--help', '--name=-a100')[1]
                self.assertNotIn('', text + self.run_cli()[1])
                self.assertNotIn('★', text)
            self.run_cli('-e', '--global', '-a100', '--name=--help')
            reset = self.run_cli('edit', '--icon=', '--name=', '--', '--help')[1]
            self.assertIn('★', reset + self.run_cli()[1])
        self.assertEqual(json.loads((self.root/'bookmarks.json').read_bytes())['bookmarks'], [{'url':url}])
        self.assertEqual(bookmarks.candidates(self.root, include_icons=True), (('', url, 'global', ''),))
        self.assertEqual(bookmarks.candidates(self.root), (('', url, 'global'),))
        self.browser.assert_not_called()

    def test_icon_literal_validation_and_edit_errors_leave_catalog_intact(self):
        self.run_cli('-a', self.url, '--name', 'One', '--icon', '🖧')
        self.run_cli('-a', 'two.example', '--name', 'Two')
        self.run_cli('-a', 'profile.example', '--name', 'One', '--profile')
        path = self.root/'bookmarks.json'
        before = path.read_bytes()
        for value in ['\n', '\x1b[0m', ' ', '\ud800', 'x' * 65, '\u0301']:
            with self.subTest(icon=repr(value)), self.assertRaisesRegex(ValueError, 'icon'):
                self.run_cli('-e', 'Two', '--icon', value)
        for args, reason in [
                (('--edit', 'One', '--name', 'Renamed'), 'both scopes'),
                (('edit', 'Two', '--name', 'One'), 'already exists'),
                (('edit', 'Two', '--name', self.url), 'already exists'),
                (('edit', 'Two', '--url', self.url), 'already exists'),
                (('edit', 'Two', '--url', 'http://unsafe.example'), 'HTTPS'),
                (('edit', '--name', 'x'), 'requires a terminal'),
                (('edit', 'Two'), 'requires a terminal'),
                (('edit', 'Absent', '--icon', 'x'), 'no saved bookmark')]:
            with self.subTest(args=args), self.assertRaisesRegex(ValueError, reason):
                self.run_cli(*args)
        self.assertEqual(path.read_bytes(), before)
        self.browser.assert_not_called()
        for value in ['\n', None, {}]:
            obj = {'schema':1, 'bookmarks':[{'url': self.url, 'icon':value}]}
            path.write_bytes(json.dumps(obj).encode())
            with self.assertRaisesRegex(ValueError, 'icon'):
                self.run_cli('--global', '-e', self.url, '--icon=')
            self.assertEqual(json.loads(path.read_bytes()), obj)

    def test_edit_picker_and_prefilled_fields_retain_selected_scope(self):
        self.run_cli('-a', self.url, '--name', 'Docs')
        self.run_cli('--profile', '-a', 'profile.example', '--name', 'Docs', '--icon', '')
        same_global = (self.root/'bookmarks.json').read_bytes()
        context = Mock()
        def select(menu, **kwargs):
            self.assertEqual(kwargs['context'], context)
            self.assertEqual(kwargs['prompt'], 'www·bookmarks·edit')
            chosen, = (e for e in menu.entries if e.id == 'profile:Docs')
            self.assertEqual(chosen.icon, '')
            return chosen
        with patch.dict(os.environ, DOTS_MENU_CONTEXT='fixture'), \
                patch.object(bookmarks.TmuxContext, 'from_environment', return_value=context), \
                patch.object(bookmarks, 'choose', side_effect=select), \
                patch('menu_input.prompt', side_effect=['new.example', 'New label', '']) as prompt, \
                patch('menu_pager.page_text') as reader:
            self.assertEqual(self.run_cli('edit')[0], 0)
        self.assertEqual([c.args for c in prompt.call_args_list], [
            ('https://profile.example', 'Bookmark URL (HTTPS)', context),
            ('Docs', 'Bookmark name (optional)', context),
            ('', 'Bookmark icon (blank for automatic)', context)])
        self.assertTrue(all(c.kwargs['back'] for c in prompt.call_args_list))
        self.assertEqual(reader.call_args.kwargs['context'], context)
        self.assertIn('Bookmark updated', reader.call_args.args[0])
        self.assertIn('dots files undo ', reader.call_args.args[0])
        self.assertEqual(bookmarks.candidates(self.root, 'profile', include_icons=True),
                         (('New label', 'https://new.example', 'profile', ''),))
        self.assertEqual((self.root/'bookmarks.json').read_bytes(), same_global)
        self.browser.assert_not_called()

    def test_edit_picker_with_fields_skips_prompts_and_handles_missing_fzf(self):
        self.run_cli('-a', self.url, '--name', 'Docs')
        with patch.dict(os.environ, TERM='xterm'), patch.object(bookmarks, 'terminal', return_value=True), \
                patch('menu_pager.page_text') as reader, patch('menu_input.prompt') as prompt:
            with patch.object(bookmarks, 'choose', side_effect=lambda menu, **kw: menu.entries[0]):
                self.assertEqual(self.run_cli('-e', '--inline', '--icon', '★')[0], 0)
            with patch('menus.terminal', return_value=True), patch('shutil.which', return_value=None), \
                    redirect_stderr(io.StringIO()):
                self.assertEqual(self.run_cli('edit', '--inline', '--icon=')[0], 2)
            self.assertIn('specify a saved name or URL', reader.call_args.args[0])
            prompt.assert_not_called()
        self.assertEqual(bookmarks.candidates(self.root, include_icons=True), (('Docs', self.url, 'global', '★'),))
        self.browser.assert_not_called()

    def test_prompt_cancel_invalid_url_and_concurrent_edits_do_not_publish(self):
        self.run_cli('-a', self.url, '--name', 'Docs')
        target = self.root/'bookmarks.json'
        before = target.read_bytes()
        with patch.dict(os.environ, TERM='xterm'), patch.object(bookmarks, 'terminal', return_value=True), \
                patch('menu_pager.page_text') as reader:
            for answers in ([bookmarks.SelectionEnded(130)], [self.url, EOFError()], [self.url, 'Docs', KeyboardInterrupt()]):
                with self.subTest(answers=answers), patch('menu_input.prompt', side_effect=answers):
                    self.assertEqual(self.run_cli('edit', 'Docs', '--inline')[0], 130)
            reader.assert_not_called()
            with patch('menu_input.prompt', side_effect=['http://bad.example']) as prompt:
                self.assertEqual(self.run_cli('edit', 'Docs')[0], 2)
                prompt.assert_called_once()
                self.assertIn('HTTPS', reader.call_args.args[0])
            self.assertEqual(target.read_bytes(), before)

            # Existing scoped and unscoped identities are pinned before any prompt.
            for unchanged in (True, False):
                foreign = self.profile/'bookmarks.json'
                def concurrent(initial, title, *args, **kwargs):
                    if title == 'Bookmark icon (blank for automatic)':
                        foreign.write_text('{"schema":1,"bookmarks":[]}')
                        return '' if unchanged else '✎'
                    return initial
                with self.subTest(unchanged=unchanged), patch('menu_input.prompt', side_effect=concurrent):
                    self.assertEqual(self.run_cli('edit', 'Docs')[0], 2)
                    self.assertIn('changed after preview', reader.call_args.args[0])
                self.assertEqual(target.read_bytes(), before)
                foreign.unlink()
        self.browser.assert_not_called()

    def test_edit_help_and_placement(self):
        with self.assertRaises(SystemExit) as end, redirect_stdout(io.StringIO()) as output:
            bookmarks.main(['edit', '--help'], open_url=self.browser, normalize_url=normalize_url)
        self.assertEqual(end.exception.code, 0)
        help_text = output.getvalue()
        for text in ('www bookmarks edit', '--url', '--name', '--icon', 'empty', '--inline', '--popup'):
            self.assertIn(text, help_text)
        for args in (('edit', 'a', '--url', 'b.example', '--inline'), ('--icon', '*'), ('--add', self.url, '--url', self.url)):
            with self.subTest(args=args), self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                self.run_cli(*args)

    def test_scope_before_edit_verb_and_literal_bookmark_named_edit(self):
        self.run_cli('--global', '--add', 'one.example', '--name', 'edit')
        self.run_cli('--profile', '--add', 'two.example', '--name', 'edit')
        self.run_cli('--profile', 'edit', 'edit', '--icon', '✦')
        self.assertEqual(bookmarks.candidates(self.root, 'global', include_icons=True),
                         (('edit', 'https://one.example', 'global', ''),))
        self.assertEqual(bookmarks.candidates(self.root, 'profile', include_icons=True),
                         (('edit', 'https://two.example', 'profile', '✦'),))
        self.run_cli('--global', '--open', 'edit')
        self.browser.assert_called_once_with('https://one.example')


if __name__ == '__main__':
    unittest.main()
