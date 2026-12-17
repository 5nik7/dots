"""Read akg 0.6 caches in an isolated Termux prefix without calling managers."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pkgs_lib import akg_index
from pkgs_lib.common import Error


def stanza(name, version='1', arch='aarch64', extra=''):
    return f'Package: {name}\nVersion: {version}\nArchitecture: {arch}\n{extra}\n\n'


class AkgIndex(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.prefix = root / '-prefix 雪'
        self.base = self.prefix / 'var/lib/akg'
        self.status = self.prefix / 'var/lib/dpkg/status'
        self.index = self.base / 'lists/main_Packages'
        self.akgur = self.base / 'akgur/index.json'
        self.index.parent.mkdir(parents=True)
        self.status.parent.mkdir()
        self.akgur.parent.mkdir()
        env = patch.dict(os.environ, {'PREFIX': str(self.prefix), 'AKG_ARCH': 'arm64',
                                      'HOME': str(root), 'PATH': str(root / 'empty')}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        for name in ('subprocess.Popen', 'socket.socket'):
            guard = patch(name, side_effect=AssertionError('offline reader attempted external operation'))
            guard.start()
            self.addCleanup(guard.stop)

    def test_debian_version_order(self):
        key = akg_index.version_key
        ordered = ['1~~', '1~rc2', '1~rc10', '1', '1-1~rc', '1-1', '1-10', '1a', '1z',
                   '1+build', '1.0', '1.0-1-2', '1.1', '1.10', '1:0', '2:0']
        self.assertEqual(sorted(reversed(ordered), key=key), ordered)
        for a, b in [('1.0', '0:01.00-0'), ('1a', '1a0'), ('3-0', '3'), ('1-001', '1-1')]:
            self.assertEqual(key(a), key(b))
        self.assertGreater(key('1.9-12'), key('1.9-2'))

    def test_debian_indexes_newest_first_per_name_and_distinct_from_status(self):
        self.index.write_text(stanza('x++', '1.9', 'all') + stanza('x++', '2', 'amd64') +
                              stanza('z', arch='arm64'))
        other = self.index.with_name('second_Packages')
        other.write_text(stanza('x++', '1.10', extra='Description: CLI tool\n more text\n'
                                'Homepage: https://example.org/project\nSection: tools\n'
                                'Depends: libfoo (>= 1)\nInstalled-Size: 12'))
        other.with_suffix('.meta').write_text('a' * 64 + '\nhttps://example.org/apt/termux-main/\n')
        self.status.write_text(stanza('x++', '1.9', extra='Status: install ok installed'))
        rows = akg_index.available()
        self.assertEqual([(p.name, p.version) for p in rows], [('x++', '1.10'), ('x++', '1.9'), ('z', '1')])
        self.assertFalse(any(p.installed or p.installed_version for p in rows))
        self.assertEqual(akg_index.best()['x++'], rows[0])
        self.assertEqual(rows[0].description, 'CLI tool')
        self.assertEqual(rows[0].repo, 'termux-main')
        self.assertEqual(rows[0].url, 'https://example.org/project')
        self.assertEqual(rows[0].details['Installed size'], '12 KiB')
        self.assertEqual(rows[0].details['Depends'], 'libfoo (>= 1)')
        other.write_text(stanza('x++', '1.8'))
        self.assertEqual(akg_index.best()['x++'].version, '1.9')

    def test_akgur_source_collision_valid_arch_and_eligibility(self):
        self.index.write_text(stanza('foo'))
        build = dict(url='https://github.com/test/tools/releases/download/v2/foo.akg',
                     sha256='b' * 64, size=12)
        valid = dict(version='2.0', description='one\ntwo', arch={'all': build, 'aarch64': build})
        packages = {'foo': valid, 'bar': dict(valid, arch={'all': build}),
                    'withdrawn': dict(valid, yanked=True), 'wrong': dict(valid, arch={'i386': build}),
                    '--help': valid, 'bad/name': valid, 'invalid-version': dict(valid, version='1;ls')}
        for field, value in [('sha256', '0'), ('size', 0), ('url', 'https://example.org/foo.akg')]:
            packages[field] = dict(valid, arch={'all': dict(build, **{field: value})})
        self.akgur.write_text(json.dumps(dict(version=1, packages=packages)))
        rows = akg_index.best()
        self.assertEqual(set(rows), {'foo', 'akgur/foo', 'akgur/bar'})
        self.assertEqual(rows['foo'].version, '1')
        self.assertEqual(rows['akgur/foo'].version, '2.0')
        self.assertEqual(rows['akgur/foo'].repo, 'akgur')
        self.assertEqual(rows['akgur/foo'].description, 'one two')
        self.assertEqual(rows['akgur/foo'].details['Architecture'], 'aarch64')
        self.assertFalse(rows['akgur/foo'].url)
        names = [row.name for row in akg_index.available(prefix='fo', summary=True)]
        self.assertEqual(names, ['akgur/foo', 'foo'])
        row, = akg_index.available(prefix='akgur/ba', summary=True)
        self.assertEqual((row.name, row.version, row.details), ('akgur/bar', '2.0', {}))
        os.environ['AKG_NO_AKGUR'] = ''
        self.assertEqual(set(akg_index.best()), {'foo'})

    def test_typed_prefix_works_with_reordered_control_fields_and_mixed_case(self):
        self.index.write_text(stanza('elsewhere') + 'Version: 1\nPackage:  choice\n\n'
                              'package: choose\nversion: 3\ndescription: short\n')
        self.assertEqual([p.name for p in akg_index.available(prefix='cho', summary=True)], ['choice', 'choose'])
        self.assertEqual(akg_index.available(prefix='unmatched'), [])
        self.status.write_text(stanza('elsewhere', extra='Status: install ok installed') +
                               stanza('choice', extra='Status: hold ok installed'))
        row, = akg_index.installed(prefix='cho', summary=True)
        self.assertEqual((row.name, row.details), ('choice', {'Hold': 'yes'}))

    def test_custom_sources_use_only_their_cache(self):
        self.index.write_text(stanza('normal'))
        self.akgur.write_text('broken')
        directory = self.base / 'lists-custom'
        directory.mkdir()
        for name, url in [('a', 'https://example.org/a'), ('b', 'http://example.org/b'),
                          ('c', 'https://example.org/a/extra')]:
            path = directory / f'{name}_Packages'
            path.write_text(stanza(name))
            path.with_suffix('.meta').write_text('digest\n' + url + '\n')
        self.assertEqual(set(akg_index.best(repos=['example.org/a/'])), {'a'})
        self.assertEqual(set(akg_index.best(repos=['https://example.org/a', 'http://example.org/b'])), {'a', 'b'})
        with self.assertRaisesRegex(Error, 'pkgs refresh'):
            akg_index.available(repos=['example.org/missing'])

    @unittest.skipIf(os.name == 'nt', 'AKG_ROOT prepends POSIX paths')
    def test_held_source_and_rooted_status(self):
        self.index.write_text(stanza('normal'))
        self.status.write_text(stanza('normal', extra='Status: install ok installed'))
        os.environ['AKG_ROOT'] = str(self.prefix.parent / 'fake') + '/'
        status = Path(os.environ['AKG_ROOT'] + str(self.status))
        status.parent.mkdir(parents=True)
        status.write_text(stanza('held', '2:1', extra='Status: hold ok installed\nAkg-Source: akgur') +
                          stanza('gone', extra='Status: deinstall ok config-files') +
                          stanza('half', extra='Status: install ok half-installed'))
        row, = akg_index.installed()
        self.assertTrue(row.installed)
        self.assertEqual((row.name, row.version, row.installed_version, row.repo), ('held', '2:1', '2:1', 'akgur'))
        self.assertEqual(row.details['Hold'], 'yes')
        self.assertEqual(set(akg_index.best()), {'normal'})

    def test_invalid_or_absent_data_cannot_be_an_empty_success(self):
        with self.assertRaisesRegex(Error, 'pkgs refresh'):
            akg_index.best()
        with self.assertRaisesRegex(Error, 'status'):
            akg_index.installed()
        self.assertFalse(self.index.exists() or self.status.exists())
        for bad in ('', 'bad', 'Package: no-version\n', stanza('-y'), stanza('a', '1;echo')):
            with self.subTest(bad=bad), self.assertRaisesRegex(Error, 'pkgs refresh'):
                self.index.write_text(bad)
                akg_index.available()
        self.status.write_text('not a status record')
        with self.assertRaisesRegex(Error, 'status'):
            akg_index.installed()
        self.index.write_text(stanza('valid'))
        self.akgur.write_text('{"version": 2}')
        with self.assertRaisesRegex(Error, 'pkgs refresh'):
            akg_index.available()

    def test_untrusted_labels_and_homepages(self):
        for url in ('https://user:password@host', 'file:///tmp/a', 'javascript:alert(0)', 'https://bad\turl'):
            self.index.write_text(stanza('one', extra=f'Homepage: {url}\nDescription: \x1b[1m\u202e' + 'z' * 2048))
            row, = akg_index.available()
            self.assertFalse(row.url)
            self.assertNotRegex(row.description, r'[\x1b\u202e]')
            self.assertLessEqual(len(row.description), 1024)


if __name__ == '__main__':
    unittest.main()
