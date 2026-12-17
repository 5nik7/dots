#!/usr/bin/env python3
"""Isolated hook, extension, private state and reversible setup checks."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch, Mock
import uuid


ROOT = Path(__file__).resolve().parents[1]
TMUX = ROOT / 'config/tmux'
sys.path.insert(0, str(TMUX))
import harness_events as events
import configure_harness_notifications as setup
SPEC = importlib.util.spec_from_file_location('test_alert_worker', TMUX / 'codex-alerts.py')
worker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worker)


@unittest.skipIf(os.name == 'nt', 'POSIX observer')
class Observers(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(prefix='harness ü ')))
        self.bin = self.home / 'bin'
        self.bin.mkdir()
        self.tools = {name: shutil.which(name) for name in ('node', 'tmux', 'bash')}
        env = {k: os.environ[k] for k in ('LD_PRELOAD', 'LD_LIBRARY_PATH') if k in os.environ}
        env.update(HOME=str(self.home), PATH=str(self.bin), TMPDIR=str(self.home),
                   LANG='C.UTF-8', TERM='xterm-256color', TERMUX_VERSION='fixture',
                   XDG_CONFIG_HOME=str(self.home / 'config'), XDG_STATE_HOME=str(self.home / 'state'),
                   XDG_CACHE_HOME=str(self.home / 'cache'), XDG_DATA_HOME=str(self.home / 'data'))
        self.enterContext(patch.dict(os.environ, env, clear=True))
        self.socket = str(self.home / 'server')
        Path(self.socket).touch()
        self.identity = dict(socket=events.attention.socket_key(self.socket), pane='%2', parent=10,
                             pid=12, starttime=33, tty=11, harness='claude', thread=str(uuid.uuid4()))
        self.previous = None

    def send(self, name, **data):
        self.previous, messages = events.transition(self.previous, self.identity,
            dict(hook_event_name=name, prompt='NEVER-STORE', transcript_path='/NEVER-READ',
                 last_assistant_message='NEVER-STORE', tool_input={'description': 'NEVER-STORE'}, **data))
        self.assertNotIn('NEVER-', json.dumps([self.previous, messages]))
        return [worker.normalize(msg, worker.preferences()) for msg in messages]

    def test_claude_question_plan_approval_and_success(self):
        self.assertEqual(self.send('SessionStart'), [])
        self.assertEqual(self.previous['state'], 'idle')
        self.assertEqual(self.send('UserPromptSubmit', prompt_id='one')[0]['kind'], 'start')
        question, = self.send('PreToolUse', tool_name='AskUserQuestion', permission_mode='plan')
        self.assertEqual((question['kind'], self.previous['state']), ('choice', 'waiting'))
        self.assertTrue(self.previous['plan'])
        self.assertFalse(self.send('PermissionRequest', tool_name='AskUserQuestion'))
        self.assertFalse(self.send('PostToolUse', tool_name='Read'))
        self.assertEqual(self.send('PostToolUse', tool_name='AskUserQuestion')[0]['request'], question['request'])
        self.assertEqual(self.previous['state'], 'working')
        approval, = self.send('PermissionRequest', tool_name='Bash')
        resolved, = self.send('PostToolUseFailure', tool_name='Bash')
        self.assertEqual((approval['kind'], approval['request']), ('approval', resolved['request']))
        self.assertFalse(self.send('PreToolUse', tool_name='ExitPlanMode'))
        ready, = self.send('PermissionRequest', tool_name='ExitPlanMode')
        self.assertTrue(self.previous['plan_ready'])
        self.assertEqual(ready['kind'], 'complete')
        dismissed, = self.send('PostToolUse', tool_name='ExitPlanMode')
        self.assertEqual(dismissed['id'], ready['id'])
        self.assertFalse(self.previous['plan'] or self.previous['plan_ready'])
        done, = self.send('Stop', prompt_id='one')
        self.assertEqual(done['message'], 'Claude Code finished')
        self.assertNotEqual(ready['id'], done['id'])
        self.assertEqual(self.previous['state'], 'idle')
        self.assertFalse(self.send('Stop'))
        self.assertEqual(self.send('SessionEnd')[0]['kind'], 'end')
        self.assertIsNone(self.previous)

    def test_interruption_stale_runs_and_unique_active_agents(self):
        self.send('UserPromptSubmit', prompt_id='one')
        for key in ('a', 'a', 'b'):
            self.send('SubagentStart', agent_id=key)
        self.assertEqual(len(self.previous['agents']), 2)
        self.send('Stop', agent_id='b')
        self.assertEqual(self.previous['state'], 'working')
        self.send('SubagentStop', agent_id='a')
        self.assertEqual(len(self.previous['agents']), 1)
        self.assertEqual(self.send('StopFailure')[0]['kind'], 'interrupt')
        self.assertFalse(self.send('Stop'))
        self.send('UserPromptSubmit', prompt_id='two')
        self.assertFalse(self.send('Stop', prompt_id='one'))
        self.assertEqual(self.send('Interrupt')[0]['kind'], 'interrupt')
        self.assertFalse(self.send('Stop'))
        self.assertEqual(self.previous['state'], 'idle')

    def test_verified_ancestry_pid_start_tty_pane_and_socket(self):
        proc = self.home / 'proc'
        records = {}
        for pid, name, parent in ((10,'bash',1), (12,'claude',10), (13,'sh',12)):
            path = proc / str(pid)
            path.mkdir(parents=True)
            stat = f'{pid} ({name}) S {parent} 12 10 11 12 ' + '0 ' * 13 + '33'
            (path / 'stat').write_text(stat)
            records[pid] = worker.status.parse_stat(stat.encode())
        data = dict(hook_event_name='SessionStart', source='startup', session_id='fixture')
        os.environ.update(TMUX=self.socket + ',123,4', TMUX_PANE='%2')
        label = b'%2 10 0\n'
        with patch.object(os, 'getppid', return_value=13), patch.object(events, 'interactive', return_value=True), \
                patch.object(worker.status, 'query', return_value=label) as lookup:
            _, owner = events.identify('claude', data, worker.status, proc)
            self.assertEqual(owner['starttime'], 33)
            self.assertEqual(owner['pid'], 12)
            self.assertEqual(owner['thread'], str(uuid.UUID(owner['thread'])))
            with self.assertRaises(ValueError):
                events.identify('pi', dict(data, pid=12, mode='tui'), worker.status, proc)
            lookup.return_value = b'%3 10 0\n'
            with self.assertRaises(ValueError):
                events.identify('claude', data, worker.status, proc)
        rows = [dict(pane='%2', pid=10, window='@7', sessions=[dict(id='$1',created=17)])]
        self.assertEqual(events.panes(self.socket, rows, records), [])
        self.assertFalse(events.attention.root().exists())
        fake = Mock()
        events.observe(fake, self.socket, owner, data)
        fake.refresh.assert_called_once_with([self.socket], timeout=.25)
        row, = events.panes(self.socket, rows, records)
        self.assertEqual(row['thread'], owner['thread'])
        self.assertEqual(row['sessions'], rows[0]['sessions'])
        self.assertFalse(row['background_wait'])
        self.assertEqual(row['state'], 'idle')
        for change in (dict(starttime=34), dict(tty=12), dict(state=b'T'), dict(ppid=9), dict(group=11),
                       dict(name=b'bash')):
            bad = dict(records)
            bad[12] = dict(records[12], **change)
            self.assertFalse(events.panes(self.socket, rows, bad))
        self.assertFalse(events.panes(self.socket, rows, records, deadline=time.monotonic()))
        self.assertFalse(events.panes(self.socket, [dict(rows[0], pane='%9')], records))
        replacement = self.home / 'replacement'
        replacement.touch()
        replacement.replace(self.socket)
        self.assertFalse(events.panes(self.socket, rows, records))
        path, = events.folder().glob('*.json')
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertNotIn('fixture', path.read_text())

    def test_pi_in_memory_lifecycle(self):
        if not self.tools['node']:
            self.skipTest('Node with TypeScript support required')
        node = self.tools['node']
        version = subprocess.check_output([node, '-p', 'process.versions.node'], text=True, cwd=self.home)
        if int(version.split('.')[0]) < 23:
            self.skipTest('requires TypeScript stripping')
        shutil.copy(TMUX / 'dots-pi.ts', self.home)
        (self.bin / 'python3').symlink_to(sys.executable)
        (self.home / 'harness_events.py').write_text(
            'import sys,json,os\nfrom pathlib import Path\n'
            'with (Path.home() / "output").open("a") as stream: print(sys.stdin.read(),file=stream)\n')
        script = self.home / 'runner.mjs'
        script.write_text("""
import observer from './dots-pi.ts';
const hooks = {}, bus = new Map();
const api = {on: (key, handler) => hooks[key] = handler, events:{
  on: (key, handler) => {bus.set(key, handler); return () => bus.delete(key)},
  emit: (key, data) => bus.get(key)?.(data),
}};
let idle=true, leaf=null;
const entries = new Map();
const ctx={mode:"rpc",isIdle:()=>idle,sessionManager:{
  getSessionId:()=> "session", getLeafId:()=>leaf, getEntry:id=>entries.get(id)
}};
const event = (key,data={}) => hooks[key](data,ctx);
const plan = (enabled, awaitingAction) => {
  const prev = leaf;
  leaf = String(entries.size+1);
  entries.set(leaf,{type:"custom",customType:"plan-mode-state",parentId:prev,
    data:{enabled,awaitingAction, get latestPlan(){throw Error("NEVER-READ")}}});
};
observer(api);
event("session_start");
event("agent_start");
ctx.mode="tui";
event("session_start");
event("ui_prompt_start",{kind:"custom"});
event("ui_prompt_end");
plan(true,false);
idle=false;event("agent_start");
api.events.emit("subagents:started",{id:"a",status:"running",description:"NEVER-STORE"});
api.events.emit("subagents:started",{id:"a",status:"running"});
api.events.emit("subagents:started",{id:"b",status:"queued"});
event("tool_execution_start",{toolName:"plan_mode_question",toolCallId:"q"});
event("ui_prompt_start",{kind:"custom",title:"NEVER-STORE"});
event("ui_prompt_end");
event("tool_execution_end",{toolCallId:"q"});
api.events.emit("subagents:failed",{id:"a"});
event("agent_before_settle",{outcome:"completed"});
plan(true,true);idle=true;
event("ui_prompt_start",{kind:"custom"});
event("ui_prompt_end");
event("agent_settled",{aborted:false});
plan(true,false);idle=false;event("agent_start");
plan(true,true);idle=true;
event("agent_before_settle",{outcome:"completed"});
event("agent_settled",{aborted:false});
event("ui_prompt_start",{kind:"custom"});
event("ui_prompt_end");
await new Promise(resolve=>setTimeout(resolve,450));
plan(false,false);idle=false;event("agent_start");
event("ui_prompt_start",{kind:"confirm"});
event("ui_prompt_end");
idle=true;
event("agent_before_settle",{outcome:"completed"});
event("agent_settled",{aborted:false});
idle=false;event("agent_start");
event("agent_before_settle",{outcome:"error"});
event("agent_settled",{aborted:false});
event("agent_start");
event("agent_settled",{aborted:true});
await event("session_shutdown");
if (bus.size) throw Error("leaked event listeners");
""")
        env = dict(os.environ, TMUX=self.socket + ',1,1', TMUX_PANE='%2')
        result = subprocess.run([node, '--experimental-strip-types', script], cwd=self.home,
                                env=env, capture_output=True, timeout=30, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        log = (self.home / 'output').read_text()
        self.assertNotIn('NEVER-', log)
        payloads = [json.loads(line) for line in log.splitlines()]
        self.assertEqual([row['event'] for row in payloads], [
            'session','start','update','question','answered','update','ready','dismissed',
            'start','ready','dismissed','start','permission','answered','complete',
            'start','interrupted','start','interrupted','end'])
        self.identity['harness'] = 'pi'
        kinds = []
        for data in payloads:
            self.previous, messages = events.transition(self.previous, self.identity, data)
            kinds.extend(worker.normalize(item, worker.preferences())['kind'] for item in messages)
            if data['event'] == 'question':
                self.assertTrue(self.previous['plan'])
                self.assertEqual(len(self.previous['agents']), 1)
        self.assertEqual(kinds.count('complete'), 3)
        self.assertEqual(kinds.count('dismiss'), 2)
        self.assertEqual(kinds.count('interrupt'), 2)
        self.assertIsNone(self.previous)

    def test_private_tmux_interactive_pi_registration(self):
        if not all(self.tools.values()) or not Path('/proc/self/stat').is_file():
            self.skipTest('Node, Bash, tmux and procfs required')
        for name, binary in self.tools.items():
            (self.bin / name).symlink_to(binary)
        (self.bin / 'python3').symlink_to(sys.executable)
        os.environ['SHELL'] = self.tools['bash']
        link = self.home / 'dots-pi.ts'
        link.symlink_to(TMUX / 'dots-pi.ts')
        node = self.tools['node']
        version = subprocess.check_output([node, '-p', 'process.versions.node'], text=True, cwd=self.home)
        if int(version.split('.')[0]) < 23:
            self.skipTest('requires TypeScript stripping')
        script = self.home / 'fixture.mjs'
        script.write_text("""
import observer from './dots-pi.ts';
const hooks={};
observer({on:(k,cb)=>hooks[k]=cb, events:{on:()=>()=>{},emit:()=>{}}});
const ctx={mode:"tui",sessionManager:{getSessionId:()=>"fixture",getLeafId:()=>null}};
hooks.session_start({},ctx);
hooks.agent_start({},ctx);
setTimeout(()=>process.exit(),30000);
""")
        def tmux(*args):
            command = [self.tools['tmux'], '-S', self.socket, *args]
            return subprocess.run(command, cwd=self.home, capture_output=True, check=True,
                                  timeout=4, text=True).stdout.strip()
        Path(self.socket).unlink()
        pane, pid = tmux('-f','/dev/null','new-session','-d','-P','-F','#{pane_id} #{pane_pid}',
                         node, '--experimental-strip-types', str(script)).split()
        self.addCleanup(tmux, 'kill-server')
        # Read only the fixture's procfs entry. No host inventory or real client.
        limit = time.monotonic() + 20
        while time.monotonic() < limit:
            with (Path('/proc') / pid / 'stat').open('rb') as stream:
                records = {int(pid): worker.status.parse_stat(stream.read(4096))}
            rows = events.panes(self.socket, [dict(pane=pane, pid=int(pid), window='@0')], records)
            if rows and rows[0]['state'] == 'working':
                self.assertEqual(rows[0]['harness'], 'pi')
                self.assertEqual(rows[0]['subagents'], 0)
                return
            time.sleep(.05)
        self.fail('private Pi observer did not register a verified foreground client')

    def cli(self, *args, code=0):
        result = subprocess.run([sys.executable, '-B', setup.__file__, *args], cwd=self.home,
                                capture_output=True, text=True, timeout=8)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertNotIn('PRIVATE', result.stdout + result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines() if line.startswith('{')]

    def test_setup_preview_guarded_merge_noop_and_drift_undo(self):
        settings = self.home / '.claude/settings.json'
        extension = self.home / '.pi/agent/extensions/dots-pi.ts'
        settings.parent.mkdir()
        other = dict(env={'SAMPLE':'PRIVATE'}, hooks={'Stop':[dict(hooks=[dict(type='command',command='PRIVATE')])]})
        original = json.dumps(other).encode()
        settings.write_bytes(original)
        preview, = self.cli()
        self.assertEqual(set(preview['changes']), {str(settings), str(extension)})
        self.assertFalse(extension.exists() or (self.home / 'state').exists())
        self.assertEqual(self.cli('--dry-run','--apply'), [preview])
        _, applied = self.cli('--apply')
        doc = json.loads(settings.read_text())
        self.assertEqual(doc['env'], other['env'])
        self.assertEqual(doc['hooks']['Stop'][0], other['hooks']['Stop'][0])
        self.assertTrue(set(setup.HOOKS).issubset(doc['hooks']))
        self.assertTrue(extension.is_symlink())
        self.assertEqual(extension.resolve(), TMUX / 'dots-pi.ts')
        self.assertEqual(self.cli('--apply')[1]['status'], 'unchanged')
        undo = ['--undo', applied['id']]
        self.assertEqual(set(self.cli(*undo)[0]['changes']), set(preview['changes']))
        installed = settings.read_bytes()
        settings.write_bytes(installed + b' ')
        self.cli(*undo, '--apply', code=2)
        self.assertTrue(extension.is_symlink())
        settings.write_bytes(installed)
        self.cli(*undo, '--apply')
        self.assertEqual(settings.read_bytes(), original)
        self.assertFalse(extension.is_symlink())

    def test_clean_install_overrides_occupied_and_invalid_destinations(self):
        os.environ.update(CLAUDE_CONFIG_DIR=str(self.home / 'Claude'), PI_CODING_AGENT_DIR='~/Pi')
        config = self.home / 'Claude/settings.json'
        link = self.home / 'Pi/extensions/dots-pi.ts'
        link.parent.mkdir(parents=True)
        link.symlink_to(self.home / 'missing')
        self.cli('--apply', code=2)
        self.assertFalse(config.exists())
        link.unlink()
        config.parent.mkdir()
        config.symlink_to(self.home / 'unowned')
        self.cli('--apply', code=2)
        self.assertTrue(config.is_symlink())
        config.unlink()
        config.write_text('{"hooks": {}, "hooks": {"PRIVATE": true}}')
        self.cli('--apply', code=2)
        self.assertFalse(link.is_symlink())
        config.unlink()
        _, result = self.cli('--apply')
        self.assertTrue(link.is_symlink())
        self.assertEqual(config.stat().st_mode & 0o777, 0o600)
        self.cli('--apply', '--undo', result['id'])
        self.assertFalse(link.is_symlink() or config.exists())


if __name__ == '__main__':
    unittest.main()
