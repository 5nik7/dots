"""Captured akg output and native-status tests with an isolated Termux prefix."""
import io
import json
import os
import sys
import unittest
from unittest.mock import Mock, patch

import test_workflows as fixtures
from pkgs_lib import streams, upgrade_output


class AkgOutput(unittest.TestCase):
    setUp = fixtures.Workflows.setUp
    invoke = fixtures.Workflows.invoke

    def test_progress_uses_native_steps_and_real_executable(self):
        meter = Mock()
        summary = upgrade_output.Output('apt', self.cfg, meter)
        summary.command_work = Mock()
        summary.begin(['/fixture/bin/akg', 'upgrade', '-y'])
        target = io.StringIO()
        formatter = streams.Formatter(target, dict(self.cfg, _manager='apt'), summary, program='akg')
        for chunk in (b'\x1b[36makg: upda', b'ting\x1b[0m 2 repositories, arch aarch64\n',
                      b'  ok https://private.invalid/?token=secret (1 updated)\n'):
            formatter.feed(chunk)
            formatter.flush_partial()
        self.assertEqual(summary.stage, 'Updating repositories')
        formatter.feed(b'2 package(s):\nNeed to download 2 MiB\n')
        self.assertEqual(summary.stage, 'Downloading')
        for verb, expected in [('Unpack', 'Unpacking'), ('Configure', 'Configuring'), ('Trigger', 'Running triggers')]:
            formatter.feed(b'  [2/2] ')
            formatter.flush_partial()
            formatter.feed((verb+'    libfoo++\n').encode())
            self.assertEqual((summary.stage, summary.package), (expected, 'libfoo++'))
            self.assertEqual(meter.update_spans.call_args.args[1:], (1, 2))
        self.assertNotIn('secret', repr(meter.update_spans.call_args_list))
        self.assertEqual(meter.update_spans.call_args.args[0][:3],
                         [('akg', summary.styles['manager']), (' ', None), ('(apt)', summary.styles['picker.muted'])])
        self.assertEqual(target.getvalue(), '')
        formatter.feed(b'Continue? [Y/n] ')
        formatter.flush_partial()
        self.assertIn('Continue?', target.getvalue())
        summary.close()
        summary.begin(['after-hook'])
        self.assertEqual(meter.update_spans.call_args.args[0][0][0], 'apt')
        summary.line('[1/1] Unpack fake', '\n', target)
        self.assertNotEqual(summary.package, 'fake')

    def test_warning_and_scripts_survive_success(self):
        summary = upgrade_output.Output('apt', self.cfg, action='install')
        summary.begin(['akg', 'install', '-y', 'akgur/widget'])
        with patch('sys.stdout', new_callable=io.StringIO) as out, patch('sys.stderr', new_callable=io.StringIO) as err:
            summary.line('fail akgur: timeout on https://private.invalid/?token=secret', '\n', err)
            summary.line('akg: foo is in termux-main and in akgur: using termux-main', '\n', err)
            summary.line('These akgur packages run scripts on install or removal:', '\n', out)
            summary.line('  widget (preinst, postinst)', '\n', out)
            self.assertIn('widget (preinst, postinst)', err.getvalue())
            summary.result(0, names=['akgur/widget'])
        self.assertIn('akg (apt)', out.getvalue())
        self.assertIn('complete', out.getvalue())
        self.assertIn('Repository refresh failed', err.getvalue())
        self.assertIn('akgur: timeout', err.getvalue())
        self.assertIn('using termux-main', err.getvalue())
        self.assertNotIn('secret', err.getvalue())

    def test_streamed_partial_repository_urls(self):
        output = io.StringIO()
        formatter = streams.Formatter(output, dict(self.cfg, _manager='apt'), program='akg')
        for part in (b'  fail https:', b'//private.invalid/?token=', b'secret: refused\n',
                     b'  fail https://private.invalid/?token=' + b'x' * 8192, b'secret\n', b'ok akgur\n'):
            formatter.feed(part)
            formatter.flush_partial()
        self.assertIn('refused', output.getvalue())
        self.assertIn('ok akgur', output.getvalue())
        self.assertNotIn('private.invalid', output.getvalue())
        self.assertNotIn('secret', output.getvalue())

    @unittest.skipIf(os.name == 'nt', 'Termux executable fixture')
    def test_native_exit_and_output_contracts(self):
        prefix = self.home/'usr'
        os.environ.update(TERMUX_VERSION='fixture', TERMUX_APP_PACKAGE_MANAGER='apt',
                          PREFIX=str(prefix), TERMUX__PREFIX=str(prefix))
        status = prefix/'var/lib/dpkg/status'
        status.parent.mkdir(parents=True)
        status.write_text('Package: demo\nVersion: 1\nStatus: install ok installed\n')
        script = '#!' + sys.executable + '\n' + r'''
import os, sys
from pathlib import Path
name = Path(sys.argv[0]).name
if name == 'dpkg-query':
    print('demo\t1\tinstalled\ttest')
elif name == 'akg':
    print('  \033[31mfail\033[0m https://private.invalid/?token=secret: network failure', file=sys.stderr)
    if os.environ.get('FIXTURE_FAILURE'):
        print('akg: all repositories failed', file=sys.stderr)
        raise SystemExit(39)
else:
    raise SystemExit(99)
'''
        for name in ('apt', 'apt-cache', 'dpkg-query', 'akg'):
            path = self.bin/name
            path.write_text(script)
            path.chmod(0o755)
        raw = '  \033[31mfail\033[0m https://private.invalid/?token=secret: network failure\n'
        for width in (40, 80, 120):
            with patch.dict(os.environ, DOTS_MENU_CAPTURE='1', COLUMNS=str(width)):
                result = self.invoke('up', '--manager', 'apt')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('akg (apt)', result.stdout)
                self.assertIn('complete', result.stdout)
                self.assertIn('network failure', result.stderr)
                self.assertNotIn('private.invalid', result.stdout + result.stderr)
                self.assertNotIn('\033', result.stdout + result.stderr)
        with patch.dict(os.environ, DOTS_MENU_CAPTURE='1', FIXTURE_FAILURE='1'):
            result = self.invoke('up', '--manager', 'apt')
            self.assertEqual(result.returncode, 39, result.stderr)
            self.assertIn('failed (exit 39)', result.stdout)
            self.assertIn('all repositories failed', result.stderr)
            self.assertEqual(result.stderr.count('network failure'), 1)
            self.assertNotIn('secret', result.stderr)
            refresh = self.invoke('refresh')
            self.assertEqual(refresh.returncode, 39)
            self.assertIn('network failure', refresh.stderr)
            self.assertNotIn('secret', refresh.stderr)
        with patch.dict(os.environ, DOTS_MENU_CAPTURE='1'):
            self.assertIn('Termux frontend', self.invoke('doctor').stdout)
            self.assertNotIn('termux_frontend', json.loads(self.invoke('doctor', '--json').stdout))
            self.assertEqual(self.invoke('refresh', '--raw').stderr, raw)
        with patch.dict(os.environ, DOTS_MENU_CAPTURE='0'):
            self.assertEqual(self.invoke('up', '--manager', 'apt').stderr, raw)


if __name__ == '__main__':
    unittest.main()
