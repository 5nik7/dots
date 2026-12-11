#!/usr/bin/env python3
"""Native recursive Git workflow. Adapted from git-it; see LICENSE."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import signal
import subprocess
import sys
from urllib.parse import urlsplit

LIB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LIB))
sys.path.insert(0, str(LIB / 'files'))
from catalog import Presentation
from file_platform import config_root, check_object
from interaction import gum_confirm
from progress import Progress, configure, eligible, permanent_output, report, tracked, sequence

from profile_config import config_path
from git_output import GitView, arguments as view_arguments, resolve as resolve_view


class GitError(ValueError):
    pass


class UsageError(GitError):
    pass


def git(path, *args, required=True):
    result = subprocess.run(['git', '-C', str(path), *map(str, args)], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, env=dict(os.environ, GIT_OPTIONAL_LOCKS='0'))
    if required and result.returncode:
        # Credentials and remote URLs can appear in Git stderr. Never echo it.
        raise GitError('Git operation failed: ' + args[0])
    return result


def text(path, *args, required=True):
    return git(path, *args, required=required).stdout.decode('utf-8', 'surrogateescape').rstrip('\n')


def records(path, *args, required=True):
    return [r.decode('utf-8', 'surrogateescape') for r in git(path, *args, required=required).stdout.split(b'\0') if r]


def root(path):
    value = text(path, 'rev-parse', '--show-toplevel', required=False)
    return Path(value).resolve() if value else None


def children(path):
    result = []
    for row in records(path, 'ls-files', '--stage', '-z'):
        meta, name = row.split('\t', 1)
        mode, oid, stage = meta.split()
        if stage != '0': raise GitError('conflicted submodule index')
        if mode == '160000': result.append((name, oid))
    return result


def child_name(path, relative):
    if not relative or Path(relative).is_absolute() or any(p in ('', '.', '..') for p in relative.split('/')):
        raise GitError('unsafe submodule path')
    cursor = path
    for part in relative.split('/'):
        cursor /= part
        check_object(cursor)
        if cursor.is_symlink() or (cursor.exists() and not cursor.is_dir()): raise GitError('unsafe submodule path')
    if (cursor / '.git').is_symlink(): raise GitError('unsafe submodule Git directory')
    names = []
    for key in records(path, 'config', '--no-includes', '--null', '--name-only', '--file', '.gitmodules', '--get-regexp', r'^submodule\..*\.path$', required=False):
        values = records(path, 'config', '--no-includes', '--null', '--file', '.gitmodules', '--get-all', key)
        if len(values) != 1: raise GitError('ambiguous submodule registration')
        if values[0] == relative: names.append(key[len('submodule.'):-len('.path')])
    if len(names) != 1: raise GitError('missing or ambiguous submodule registration')
    return names[0]


def upstream(path):
    branch = text(path, 'symbolic-ref', '--quiet', '--short', 'HEAD')
    remote = text(path, 'config', '--get', 'branch.' + branch + '.remote')
    ref = text(path, 'config', '--get-all', 'branch.' + branch + '.merge')
    if remote == '.' or '\n' in ref or not ref.startswith('refs/heads/'): raise GitError('requires one attached upstream')
    tracking = 'refs/remotes/' + remote + '/' + ref[len('refs/heads/'):]
    git(path, 'check-ref-format', ref)
    git(path, 'check-ref-format', tracking)
    return branch, remote, ref, tracking


def in_progress(path):
    for name in ('MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'rebase-merge', 'rebase-apply', 'sequencer'):
        value = Path(text(path, 'rev-parse', '--git-path', name))
        if (value if value.is_absolute() else path / value).exists(): return True
    return False


def clean(path):
    return (not in_progress(path) and git(path, 'diff', '--cached', '--quiet', '--ignore-submodules=none', '--', required=False).returncode == 0
            and not records(path, 'status', '--porcelain=v1', '-z', '--untracked-files=all', '--ignore-submodules=all'))


def status_files(path, ignore='none'):
    rows = iter(records(path, 'status', '--porcelain=v1', '-z', '--untracked-files=all', '--ignore-submodules=' + ignore))
    files = []
    for row in rows:
        xy, name = row[:2], row[3:]
        old = next(rows) if 'R' in xy or 'C' in xy else ''
        files.append(dict(path=name, xy=xy, old_path=old))
    return files


class Workflow:
    def __init__(self, args):
        self.args = args
        self.root = root(Path(args.directory).resolve())
        if self.root is None: raise GitError('not inside a Git worktree')
        self.ui = Presentation()
        try: self.view = resolve_view(args, self.ui)
        except ValueError as error: raise UsageError(str(error)) from None
        self.output = GitView(self.ui, self.view, args.full_paths, root=self.root) if self.view else None
        self.events, self.locks, self.order = [], [], []
        self.presentation_roles = {}
        self.visited, self.blocked = set(), set()
        self.parents, self.snapshots, self.destinations = {}, {}, {}
        self.owners, self.aliases = set(), {}
        self.failed = False
        self.scope_rows = None
        self.wiki = None
        self.package_update = None
        self.package_selected = False
        if getattr(args, 'scoped_publish', False):
            from inspection import selection, selection_hash
            try:
                self.scope_rows = selection(self.root, args.path, args.all_submodules)
            except ValueError as error:
                raise UsageError(str(error)) from None
            self.scope_hash = selection_hash(self.scope_rows)
        if not args.no_config and (args.command == 'publish' or self.ui.color or self.ui.icons):
            try:
                config = Path(args.config or config_path('git.conf'))
                if config.exists():
                    if config.is_symlink() or not config.is_file(): raise GitError('configuration must be a regular file')
                    for row in records(self.root, 'config', '--no-includes', '--null', '--file', str(config), '--list'):
                        key, _, value = row.partition('\n')
                        if key == 'dots-git.owner' and '/' in value and '\n' not in value: self.owners.add(value)
                        elif key == 'dots-git.hostalias' and '=' in value:
                            alias, host = value.split('=', 1); self.aliases[alias.lower()] = host.lower()
                        else: raise GitError('invalid publication configuration')
                elif args.config: raise GitError('configuration does not exist')
            except (GitError, OSError, ValueError):
                self.owners, self.aliases = set(), {}
                if args.command == 'publish': raise
        if self.ui.icons:
            from git_identity import Identities
            self.ui._git_identities = Identities()
            self.ui._git_identities.aliases = self.aliases

    def role(self, role):
        return self.ui.resources.git_style(role)

    def owned(self, path):
        if not self.owners: return False
        branch = text(path, 'symbolic-ref', '--quiet', '--short', 'HEAD', required=False)
        remote = text(path, 'config', '--get', 'branch.' + branch + '.remote', required=False) or 'origin'
        url = text(path, 'remote', 'get-url', '--', remote, required=False)
        if '://' in url:
            parsed = urlsplit(url); host, repo = parsed.hostname or '', parsed.path
        elif re.match(r'^(?:[^/@:]+@)?[^/:]+:', url):
            host, repo = url.split(':', 1); host = host.split('@')[-1]
        else: return False
        host = self.aliases.get(host.lower(), host.lower())
        return host + '/' + repo.strip('/').rpartition('/')[0] in self.owners

    def display_remote(self, path, branch):
        from inspection import Inspection
        if not hasattr(self, '_inspection'): self._inspection = Inspection(self.root)
        return self._inspection.remote(path, branch)

    def metadata(self, path):
        branch = text(path, 'symbolic-ref', '--quiet', '--short', 'HEAD', required=False)
        row = dict(path=str(path), head=text(path, 'rev-parse', '--verify', 'HEAD', required=False),
                   remote=self.display_remote(path, branch))
        try: row['upstream'] = upstream(path)[3]
        except (GitError,ValueError): row['upstream'] = None
        return row

    @staticmethod
    def file_role(xy):
        if 'U' in xy or xy in ('AA','DD'): return 'conflict'
        if xy == '??': return 'untracked'
        if xy == '!!': return 'ignored'
        for marker, role in (('D','deleted'),('R','renamed'),('C','copied'),('A','added')):
            if marker in xy: return role
        return 'modified' if len(xy)>1 and xy[1] != ' ' else 'staged'

    @staticmethod
    def file_label(xy):
        if xy == '??': return 'untracked'
        if 'U' in xy or xy in ('AA', 'DD'): return 'conflict'
        label = 'staged' if xy[0] != ' ' else ''
        if xy[1] != ' ': label += (' + ' if label else '') + 'modified'
        if 'D' in xy: label += ' deleted'
        if 'R' in xy: label += ' renamed'
        return label

    def event(self, path, state, detail, file='', xy=''):
        row = dict(path=str(path), status=state, detail=detail, file=file, xy=xy)
        self.events.append(row)
        if state in ('blocked', 'failed'): self.failed = True
        if not self.args.json:
            self.render_event(path, state, detail, file, xy)

    def render_event(self, path, state, detail, file='', xy='', stream=None):
        ui = Presentation(stream) if stream is not None else Presentation(sys.stderr) if state in ('blocked', 'failed') else self.ui
        if self.output is not None and stream is None:
            if path not in self.presentation_roles:
                self.presentation_roles[path] = 'repo_owned' if self.owned(path) else 'repo'
            fields = None
            if state == 'planned' and path in self.destinations:
                destination = self.destinations[path]
                fields = [('Branch', destination[0]), ('Push to', destination[5]),
                          ('Target', destination[2]), ('Message', self.args.message)]
            self.output.event(path, state, detail, file, xy, ui=ui, repo_role=self.presentation_roles[path], fields=fields)
            if self.view == 'verbose' and state == 'planned' and root(path) == path:
                metadata = self.metadata(path)
                with permanent_output(fresh_line=self.ui.stream):
                    self.output.metadata(metadata)
            return
        with permanent_output(fresh_line=ui.stream):
            self.render_plain_event(ui, path, state, detail, file, xy)

    def render_plain_event(self, ui, path, state, detail, file, xy):
        if ui.icons and not hasattr(self.ui, '_git_identities'):
            from git_identity import Identities
            self.ui._git_identities = Identities()
            self.ui._git_identities.aliases = self.aliases
        if hasattr(self.ui, '_git_identities'):
            ui._git_identities = self.ui._git_identities
        role = 'blocked' if state in ('blocked', 'failed') else 'clean' if state in ('published', 'updated', 'clean', 'unchanged') else 'modified' if state == 'pending' else state
        marker = ('\uf00d' if ui.icons else '[x]') if role == 'blocked' else ('\uf00c' if ui.icons else '[+]') if role == 'clean' else ('\uf071' if ui.icons else '[!]')
        ui.repository_detail('Repository', path, str(path) if self.args.full_paths else path.name, self.role('repo_owned' if self.owned(path) else 'repo'))
        ui.detail('Status', marker + ' ' + state, self.role(role))
        if file:
            ui.resource_detail(self.file_label(xy) if xy else 'File', path / file,
                               display=str(path / file) if self.args.full_paths else file,
                               label_code=self.role(self.file_role(xy)) if xy else None, path_components=True)
            if not xy: ui.detail('Details', detail)
        elif state == 'planned' and self.args.command == 'publish' and path in self.destinations:
            destination = self.destinations[path]
            ui.detail_spans('Details', [('branch ', None), (ui.branch_label(destination[0]), self.role('branch')),
                                      (': publish to ' + destination[5] + ' → ', None),
                                      (ui.branch_label(destination[2]), self.role('branch')),
                                      ('; message: ' + self.args.message, None)])
        elif state == 'planned' and self.args.command == 'sync' and detail.startswith('fetch '):
            prefix = 'fetch and fast-forward/check out '
            suffix = '; remote state not checked'
            tracking = detail.removeprefix(prefix).removesuffix(suffix)
            ui.detail_spans('Details', [(prefix, None), (ui.branch_label(tracking), self.role('branch')), (suffix, None)])
        elif state == 'pending' and detail.startswith('Submodule '):
            suffix = ' differs from the parent index; record its pointer separately. Parent index was not changed by this command.'
            relative = detail.removeprefix('Submodule ').removesuffix(suffix)
            child = path / relative
            ui.detail_spans('Details', [('Submodule ', None),
                (ui.repository_label(child, relative), self.role('repo_owned' if self.owned(child) else 'repo')), (suffix, None)])
        elif state != 'unchanged': ui.detail('Details', detail)

    def lock(self, path):
        if self.args.dry_run: return
        common = Path(text(path, 'rev-parse', '--git-common-dir'))
        common = (common if common.is_absolute() else path / common).resolve() / 'git-it.lock'
        if common in self.locks: return
        try: common.mkdir()
        except OSError: raise GitError('another dots git or git-it operation holds the lock (or a stale lock needs manual inspection)') from None
        self.locks.append(common)

    def status(self):
        rows, reasons, parents = [], {}, {}
        def visit(path, parent=None):
            parents[str(path)] = str(parent) if parent else None
            with sequence('Inspect '+path.name, 2) as phases:
                with phases.step('Inspect repository'):
                    report('Inspecting repositories · ' + path.name)
                    row = dict(path=str(path), branch='', status='clean', ahead=None, behind=None, files=[])
                    rows.append(row)
                    if root(path) != path:
                        row['status'] = 'missing'; self.failed = True; return
                    row['branch'] = text(path, 'symbolic-ref', '--quiet', '--short', 'HEAD', required=False)
                    if not row['branch']:
                        commit = text(path, 'rev-parse', '--short', 'HEAD', required=False)
                        if commit: row['branch'] = 'detached ' + commit
                    row['files'] = status_files(path)
                    if row['files']: row['status'] = 'modified'
                    if any('U' in f['xy'] or f['xy'] in ('AA', 'DD') for f in row['files']): row['status'] = 'conflict'
                    try:
                        tracking = upstream(path)[3]
                        row['ahead'], row['behind'] = map(int, text(path, 'rev-list', '--left-right', '--count', 'HEAD...' + tracking).split())
                    except (GitError, ValueError): pass
                    try: links = children(path)
                    except GitError as error:
                        reasons[str(path)] = str(error)
                        row['status'] = 'blocked'; self.failed = True; return
                with phases.step('Inspect descendants'), sequence('Inspect submodules', len(links), unit='repo') as descendants:
                    for relative, _ in links:
                        with descendants.step(relative):
                            child = path / relative
                            parents[str(child)] = str(path)
                            try: child_name(path, relative)
                            except (GitError, ValueError):
                                rows.append(dict(path=str(child), branch='', status='blocked', ahead=None, behind=None, files=[])); self.failed = True; continue
                            visit(child, path)
        with sequence('Git status', 2 if self.wiki and self.wiki.row and not self.wiki.only else 1, unit='repo') as repositories:
            with repositories.step(self.root.name): visit(self.root)
            if self.wiki and self.wiki.only:
                rows[0]['kind']='wiki'
            if self.wiki and self.wiki.row and not self.wiki.only:
                with repositories.step('Wiki'):
                    if self.wiki.row['availability']=='available': visit(self.wiki.path)
                    else: rows.append(dict(path=str(self.wiki.path),branch='',status='missing',ahead=None,behind=None,files=[]))
                next(row for row in rows if row['path']==str(self.wiki.path))['kind']='wiki'
                reasons[str(self.wiki.path)]='Associated wiki repository' if self.wiki.row['availability']=='available' else 'Wiki unavailable; skipped. Use dots wiki init.'
        if self.args.json:
            print(json.dumps(dict(schema=1, remote_state='cached', repositories=rows, complete=not self.failed), ensure_ascii=True))
        else:
            if self.output:
                self.ui.emit()
                self.output.root = self.root
                companion = str(self.wiki.path) if self.wiki and self.wiki.row and not self.wiki.only else None
                self.output.forest(parents, companion=companion)
            else: self.ui.heading('Git status')
            for row in rows:
                path = Path(row['path'])
                label = str(path) if self.args.full_paths else path.name
                if not self.args.full_paths and sum(Path(r['path']).name == path.name for r in rows) > 1:
                    label = (str(path.relative_to(self.root)) if path.is_relative_to(self.root) else str(path)) if path != self.root else path.name + ' (root)'
                if self.output:
                    display = dict(row)
                    reason = reasons.get(str(path), '')
                    if reason and reason != 'Associated wiki repository': display['reason'] = reason
                    if row['status'] not in ('missing', 'blocked'):
                        branch = row['branch']
                        display['remote'] = self.display_remote(path, '' if branch.startswith('detached ') else branch)
                    self.output.status(display, label)
                    continue
                self.ui.emit()
                self.ui.repository_detail('Repository', path, label, self.role('repo_owned' if self.owned(path) else 'repo'))
                self.ui.detail('Branch', self.ui.branch_label(row['branch']), self.role('detached' if row['branch'].startswith('detached ') else 'branch'))
                self.ui.detail('Status', row['status'], self.role(row['status']))
                if str(path) in reasons: self.ui.detail('Reason', reasons[str(path)])
                if row['ahead'] is not None:
                    self.ui.detail('Tracking', str(row['ahead']) + ' ahead', self.role('ahead'))
                    self.ui.detail('', str(row['behind']) + ' behind (cached)', self.role('behind'))
                for file in row['files']:
                    self.ui.resource_detail(self.file_label(file['xy']), path / file['path'],
                                            display=str(path / file['path']) if self.args.full_paths else file['path'],
                                            label_code=self.role(self.file_role(file['xy'])), path_components=True)
                    if file['old_path']:
                        self.ui.resource_detail('From', path / file['old_path'],
                                                display=str(path / file['old_path']) if self.args.full_paths else file['old_path'], path_components=True)
            changed = sum(r['status'] != 'clean' for r in rows)
            summary = f'{len(rows)} repositories / {changed} changed or unavailable / {len(rows)-changed} clean'
            if self.output and self.view != 'verbose': return
            if self.output:
                self.output.fields_box([('Repositories', summary),
                                        ('Remote', 'Remote state uses local tracking refs; no fetch performed.')])
            else:
                self.ui.emit('  ' + summary)
                self.ui.emit('  Remote state uses local tracking refs; no fetch performed.')

    def foreground_git(self, path, *args, phase=None):
        # Hooks, filters and credential helpers can write to the controlling
        # terminal even though git() captures stdout and stderr.
        with permanent_output(resume=False):
            if phase and (self.view == 'verbose' and not self.args.json or eligible()):
                Presentation(sys.stderr).detail('Phase', phase)
            return git(path, *args)

    def fetch(self, path, remote, ref, tracking):
        self.foreground_git(path, '-c', 'fetch.recurseSubmodules=false', 'fetch', '--quiet', '--no-tags', '--no-recurse-submodules', '--refmap=', '--', remote, ref + ':' + tracking,
                            phase='Fetching upstream · ' + path.name)

    def topology(self, path, target):
        old = {name for name, _ in children(path)}
        new = set()
        for row in records(path, 'ls-tree', '-r', '-z', target):
            meta, name = row.split('\t', 1)
            if meta.startswith('160000 '):
                new.add(name)
                # Validate components without requiring the future .gitmodules.
                cursor = path
                if Path(name).is_absolute() or any(p in ('', '.', '..') for p in name.split('/')): raise GitError('unsafe new submodule path')
                for part in name.split('/'):
                    cursor /= part; check_object(cursor)
                    if cursor.is_symlink(): raise GitError('unsafe new submodule path')
                if name not in old and cursor.exists(): raise GitError('occupied new submodule path')
        if not old <= new: raise GitError('submodule removal or replacement needs manual review')

    def changed_files(self, path, before):
        if not self.output: return
        try:
            after = text(path, 'rev-parse', 'HEAD')
            if after == before: return
            rows = iter(records(path, 'diff', '--no-ext-diff', '--no-textconv', '--name-status', '-z', '--find-renames', before, after, '--'))
            files = []
            for status in rows:
                old = next(rows)
                new = next(rows) if status[0] in ('R', 'C') else old
                files.append(dict(xy=status[0] + ' ', path=new, old_path=old if new != old else '', changed=True))
        except (ValueError, OSError, StopIteration, IndexError):
            with permanent_output(fresh_line=self.ui.stream):
                self.output.fields_box([('Files', 'Change list unavailable; inspect the repository history.')], gutter='  ')
            return
        if files:
            with permanent_output(fresh_line=self.ui.stream):
                self.output.file_list(path, files)

    @tracked('Synchronizing repositories')
    def sync(self, path, pinned=None, parent=None, relative=None):
        with sequence('Synchronize '+path.name, 3) as stages:
            try:
                with stages.step('Inspect repository'):
                    report('Inspecting repository · ' + path.name)
                    if path in self.visited: raise GitError('repeated repository in traversal')
                    self.visited.add(path); self.lock(path)
                    if not clean(path): raise GitError('local edits, staged changes, untracked files, or an operation in progress')
                    before = text(path, 'rev-parse', '--verify', 'HEAD')
                    remote = ref = tracking = ''
                    if pinned is None: _, remote, ref, tracking = upstream(path)
                    elif self.args.remote:
                        name = child_name(parent, relative)
                        branch = text(parent, 'config', '--get', 'submodule.' + name + '.branch', required=False) or text(parent, 'config', '--file', '.gitmodules', '--get', 'submodule.' + name + '.branch', required=False)
                        if branch == '.': branch = text(parent, 'symbolic-ref', '--quiet', '--short', 'HEAD')
                        if branch:
                            attached = text(path, 'symbolic-ref', '--quiet', '--short', 'HEAD', required=False)
                            remote = text(path, 'config', '--get', 'branch.' + attached + '.remote', required=False) or 'origin'
                            if remote == '.': remote = 'origin'
                            ref, tracking = 'refs/heads/' + branch, 'refs/remotes/' + remote + '/' + branch
                            git(path, 'check-ref-format', ref); git(path, 'check-ref-format', tracking)
                        else: _, remote, ref, tracking = upstream(path)
                with stages.step('Update repository'):
                    if self.args.dry_run:
                        detail = f'fetch and fast-forward/check out {remote}/{ref}; remote state not checked' if remote else f'check out parent-recorded commit {pinned}; missing objects may need download'
                        self.event(path, 'planned', detail)
                    else:
                        if remote:
                            self.fetch(path, remote, ref, tracking)
                            target = text(path, 'rev-parse', '--verify', tracking + '^{commit}')
                        else:
                            target = pinned
                            if git(path, 'cat-file', '-e', target + '^{commit}', required=False).returncode:
                                branch = text(path, 'symbolic-ref', '--quiet', '--short', 'HEAD', required=False)
                                source = text(path, 'config', '--get', 'branch.' + branch + '.remote', required=False) or 'origin'
                                self.foreground_git(path, 'fetch', '--quiet', '--no-tags', '--no-recurse-submodules', '--', source, target,
                                                    phase='Fetching recorded commit')
                        if not clean(path) or text(path, 'rev-parse', 'HEAD') != before: raise GitError('repository changed during fetch')
                        if pinned is None:
                            if git(path, 'merge-base', '--is-ancestor', target, 'HEAD', required=False).returncode == 0:
                                self.event(path, 'unchanged', 'already current or locally ahead; local commits retained')
                            else:
                                if git(path, 'merge-base', '--is-ancestor', 'HEAD', target, required=False).returncode: raise GitError('local and upstream histories diverged')
                                self.topology(path, target)
                                self.foreground_git(path, '-c', 'submodule.recurse=false', 'merge', '--ff-only', '--no-edit', '--no-overwrite-ignore', target,
                                                    phase='Updating repository · ' + path.name)
                                self.event(path, 'updated', 'fast-forwarded upstream')
                        elif before == target: self.event(path, 'unchanged', 'at selected submodule commit')
                        else:
                            if not text(path, 'for-each-ref', '--format=%(refname)', '--contains', before, 'refs/remotes/'):
                                raise GitError('refusing to leave a submodule commit without remote reachability evidence')
                            self.topology(path, target)
                            self.foreground_git(path, '-c', 'submodule.recurse=false', 'checkout', '--quiet', '--detach', '--no-overwrite-ignore', target, '--',
                                                phase='Updating repository · ' + path.name)
                            self.event(path, 'updated', 'checked out selected commit; parent pointer is not staged')
                        self.changed_files(path, before)
                with stages.step('Synchronize descendants'):
                    report('Discovering submodules · ' + path.name)
                    links = children(path)
                    with sequence('Submodule synchronization', len(links), unit='repo') as descendants:
                        for relative, oid in links:
                            with descendants.step(relative):
                                child = path / relative
                                try:
                                    child_name(path, relative)
                                    if root(child) != child:
                                        if not self.args.init: raise GitError('not initialized; use sync --init to permit downloading this submodule')
                                        if self.args.dry_run:
                                            self.event(child, 'planned', 'initialize at recorded commit; deeper structure requires download'); continue
                                        if child.exists() and any(child.iterdir()): raise GitError('uninitialized submodule directory is not empty')
                                        self.foreground_git(path, '-c', 'submodule.recurse=false', '--literal-pathspecs', 'submodule', 'update', '--init', '--checkout', '--', relative,
                                                            phase='Updating repository · ' + path.name)
                                    self.sync(child, oid, path, relative)
                                except (GitError, OSError, ValueError) as error: self.event(child, 'blocked', str(error))
            except (GitError, OSError, ValueError) as error: self.event(path, 'blocked', str(error))

    def fingerprint(self, path):
        digest = hashlib.sha256()
        for args in [('rev-parse', 'HEAD'), ('status', '--porcelain=v1', '-z', '--untracked-files=all', '--ignore-submodules=all'),
                     ('diff', '--cached', '--binary', '--no-ext-diff', '--no-textconv')]: digest.update(git(path, *args).stdout)
        if self.args.all:
            digest.update(git(path, 'diff', '--binary', '--no-ext-diff', '--no-textconv', '--ignore-submodules=all').stdout)
            for name in records(path, 'ls-files', '--others', '--exclude-standard', '-z'):
                file = path / name
                if file.is_symlink(): digest.update(os.fsencode(os.readlink(file)))
                elif file.is_file(): digest.update(git(path, 'hash-object', '--no-filters', '--', str(file)).stdout)
                else: raise GitError('unsupported untracked object')
        return digest.hexdigest()

    def collect(self, path, parent=None):
        self.parents[path] = parent
        try:
            if path in self.visited: raise GitError('repeated repository')
            self.visited.add(path); self.lock(path)
            for relative, _ in children(path):
                child = path / relative
                try:
                    child_name(path, relative)
                    if root(child) != child: raise GitError('initialize the submodule before recursive publication')
                    self.collect(child, path)
                    if child in self.blocked: self.blocked.add(path)
                except (ValueError, OSError) as error:
                    self.blocked.add(path); self.event(child, 'blocked', str(error))
            self.snapshots[path] = self.fingerprint(path)
            self.order.append(path)
        except (ValueError, OSError) as error:
            self.blocked.add(path); self.event(path, 'blocked', str(error))

    def needed(self, path):
        if path == self.root and self.package_selected: return True
        if git(path, 'diff', '--cached', '--quiet', '--ignore-submodules=none', '--', required=False).returncode: return True
        if self.args.all and status_files(path, 'all'): return True
        parent = self.parents[path]
        if parent:
            relative = path.relative_to(parent).as_posix()
            rows = records(parent, 'ls-files', '--stage', '-z', '--', ':(literal)' + relative)
            if len(rows) != 1 or rows[0].split('\t')[0].split()[1] != text(path, 'rev-parse', 'HEAD'): return True
        try: tracking = upstream(path)[3]
        except GitError: return False
        return git(path, 'merge-base', '--is-ancestor', 'HEAD', tracking, required=False).returncode != 0

    def destination(self, path):
        branch, remote, ref, tracking = upstream(path)
        for key in ('remote.' + remote + '.push', 'branch.' + branch + '.pushRemote', 'remote.pushDefault'):
            if git(path, 'config', '--get-all', key, required=False).returncode == 0: raise GitError('ambiguous push configuration')
        if text(path, 'config', '--bool', '--get', 'remote.' + remote + '.mirror', required=False) == 'true': raise GitError('mirror push is not supported')
        url = text(path, 'remote', 'get-url', '--push', '--all', '--', remote)
        if not url or '\n' in url: raise GitError('requires one push URL')
        if '://' in url:
            parsed = urlsplit(url); host, repo = parsed.hostname or '', parsed.path
            safe = parsed.scheme + '://' + (parsed.hostname or '') + parsed.path
        elif re.match(r'^(?:[^/@:]+@)?[^/:]+:', url):
            host, repo = url.split(':', 1); host = host.split('@')[-1]; safe = host + ':' + repo
        else: host, repo, safe = '', url, url
        repo = repo.split('?')[0].split('#')[0].strip('/')
        host = self.aliases.get(host.lower(), host.lower())
        if not host or host + '/' + repo.rpartition('/')[0] not in self.owners: raise GitError('push URL is not owned by a configured host/namespace')
        return branch, remote, ref, tracking, url, safe.split('?')[0].split('#')[0]

    def recheck_scope(self):
        if self.scope_rows is not None:
            from inspection import selection, selection_hash
            if selection_hash(selection(self.root, self.args.path, self.args.all_submodules)) != self.scope_hash:
                raise GitError('submodule selection changed after preview')

    def report_parent_pointers(self):
        if self.scope_rows is None or self.args.dry_run:
            return
        for row in self.scope_rows:
            if row['availability'] != 'available':
                continue
            head = text(Path(row['path']), 'rev-parse', '--verify', 'HEAD', required=False)
            if head and head != row['recorded_commit']:
                self.event(Path(row['parent']), 'pending', 'Submodule ' + str(Path(row['path']).relative_to(row['parent']))
                           + ' differs from the parent index; record its pointer separately. Parent index was not changed by this command.')

    def publish(self, *, fresh_line=False):
        with sequence('Git publication', 3, fresh_line=fresh_line) as stages:
            with stages.step('Prepare publication'), sequence('Prepare publication', 3 if getattr(self.args, 'update_packages', False) else 2) as preparation_steps:
                if getattr(self.args, 'update_packages', False):
                    with preparation_steps.step('Prepare package manifest'):
                        try:
                            from package_publish import Stage
                            self.package_update = Stage(self.root, quiet=self.args.json or self.args.dry_run)
                            path = self.package_update.path
                            if not path.resolve().is_relative_to(self.root) or root(path.parent) != self.root:
                                raise GitError('package manifest must belong to the selected root worktree')
                            self.package_relative = path.relative_to(self.root).as_posix()
                            ignored = git(self.root, 'check-ignore', '--quiet', '--', self.package_relative, required=False).returncode
                            if ignored not in (0, 1): raise GitError('could not check package manifest ignore rules')
                            if ignored == 0:
                                raise GitError('package manifest is ignored; adjust ignore rules before publishing')
                            changes = [row for row in status_files(self.root) if row['path'] == self.package_relative or row['old_path'] == self.package_relative]
                            if any(row['xy'][0] not in (' ', '?') and row['xy'][1] != ' ' or 'U' in row['xy'] or 'R' in row['xy'] for row in changes):
                                raise GitError('package manifest has conflicting or partially staged edits; reconcile it before publishing')
                            indexed = git(self.root, 'show', ':'+self.package_relative, required=False)
                            content = self.package_update.content.encode('utf-8')
                            self.package_selected = (indexed.returncode != 0 or indexed.stdout != content or
                                                     not path.exists() or path.read_bytes() != content)
                            self.event(self.root, 'selected', 'Refresh and include the current profile package manifest; preserve edits', self.package_relative)
                        except (ValueError, OSError) as error:
                            self.event(self.root, 'blocked', str(error)); return
                with preparation_steps.step('Collect repositories'):
                    if self.scope_rows is None:
                        with Progress('Collecting publish inputs'): self.collect(self.root)
                    else:
                        with Progress('Collecting publish inputs'):
                            for row in self.scope_rows:
                                if row['availability'] != 'available':
                                    self.event(Path(row['path']), 'blocked', row['reason'])
                                else:
                                    self.collect(Path(row['path']))
                        if not self.args.json:
                            with permanent_output(fresh_line=self.ui.stream):
                                fields = [('Scope', 'Only selected subtrees will publish; excluded parent indexes remain unchanged.')]
                                if not self.scope_rows: fields.append(('Result', 'No registered submodules.'))
                                if self.output: self.output.fields_box(fields)
                                else:
                                    for label, value in fields: self.ui.detail(label, value)
                    if self.wiki: self.wiki.collect()
                with preparation_steps.step('Review publication'):
                    if self.output:
                        with permanent_output(fresh_line=self.ui.stream): self.ui.heading('Publish preview')
                    expected = set()
                    for path in self.order:
                        parent = self.parents[path]
                        try:
                            if path in self.blocked: raise GitError('required child or preflight check failed')
                            if not self.needed(path) and path not in expected:
                                self.event(path, 'unchanged', 'no selected changes or known ahead commits (remote state not fetched)'); continue
                            if in_progress(path): raise GitError('Git operation in progress')
                            destination = self.destination(path)
                            self.destinations[path] = destination
                            self.event(path, 'planned', f'branch {destination[0]}: publish to {destination[5]} → {destination[2]}; message: {self.args.message}')
                            if parent: expected.add(parent)
                            for row in status_files(path):
                                if self.output: self.output.renames[str(path),row['path']] = row['old_path']
                                if self.args.all or row['xy'][0] not in (' ', '?'): self.event(path, 'selected', row['xy'] + ' ' + row['path'], row['path'], row['xy'])
                            if self.output: self.output.flush_selected(path)
                        except (ValueError, OSError) as error:
                            self.blocked.add(path)
                            if parent: self.blocked.add(parent)
                            self.event(path, 'blocked', str(error))
                    if self.output and expected:
                        with permanent_output(fresh_line=self.ui.stream):
                            self.output.fields_box([('Pointers', 'Published child pointers may be staged in their parents.')])
                    if self.args.dry_run or not self.destinations:
                        self.report_parent_pointers()
                        return
                    if not self.args.yes:
                        if not sys.stdin.isatty(): raise UsageError('publish requires a terminal confirmation or --yes')
                        if self.args.json:
                            for row in self.events:
                                self.render_event(Path(row['path']), row['status'], row['detail'], row['file'], row['xy'], sys.stderr)
                        with permanent_output(resume=False):
                            approved = None if self.args.json else gum_confirm('Publish the selected changes?', 'Publish')
                            if approved is None:
                                print('Publish the selected changes? [y/N] ', end='', file=sys.stderr, flush=True)
                                approved = input().lower() == 'y'
                        if not approved:
                            stages.cancel()
                            self.event(self.root, 'cancelled', 'nothing committed or pushed'); return
                    if self.package_update:
                        try: self.package_update.verify()
                        except (ValueError, OSError) as error:
                            self.event(self.root, 'blocked', str(error)); return
            with stages.step('Publish repositories'):
                with sequence('Publishing repositories', len(self.order), unit='repo') as repositories:
                    for completed, path in enumerate(self.order):
                        with repositories.step(path.name), sequence('Publish '+path.name, 5) as publication_steps:
                            report('Publishing repositories · ' + path.name, completed, len(self.order))
                            parent = self.parents[path]
                            try:
                                with publication_steps.step('Verify publication'):
                                    self.recheck_scope()
                                    if path in self.blocked: raise GitError('a required child or preflight check failed')
                                    if self.fingerprint(path) != self.snapshots[path] or (parent and self.fingerprint(parent) != self.snapshots[parent]): raise GitError('publish inputs changed after preview')
                                    if in_progress(path): raise GitError('Git operation in progress')
                                    if not self.needed(path):
                                        self.event(path, 'unchanged', 'no selected changes or known ahead commits'); continue
                                    if self.wiki and path==self.wiki.path: self.wiki.validate(True)
                                    dest = self.destination(path)
                                    if dest != self.destinations.get(path): raise GitError('branch or destination changed after preview')
                                    branch, remote, ref, tracking, url, _ = dest
                                    self.fetch(path, remote, ref, tracking)
                                    if git(path, 'merge-base', '--is-ancestor', tracking, 'HEAD', required=False).returncode: raise GitError('remote is ahead or diverged; sync or resolve manually before publishing')
                                    if self.fingerprint(path) != self.snapshots[path] or self.destination(path) != dest: raise GitError('inputs or destination changed during preflight')
                                    self.recheck_scope()
                                with publication_steps.step('Prepare selected changes'):
                                    if path == self.root and self.package_update:
                                        self.package_update.apply()
                                        self.foreground_git(path, 'add', '--', ':(literal)' + self.package_relative)
                                        self.event(path, 'updated' if self.package_selected else 'unchanged',
                                                   'Package manifest refreshed and staged' if self.package_selected else 'Package manifest already current',
                                                   self.package_relative)
                                    if self.args.all: self.foreground_git(path, 'add', '--all', '--', '.', *[':(top,exclude,literal)' + name for name, _ in children(path)])
                                with publication_steps.step('Commit selected changes'):
                                    if git(path, 'diff', '--cached', '--quiet', '--ignore-submodules=none', '--', required=False).returncode:
                                        self.foreground_git(path, 'commit', '-m', self.args.message,
                                                            phase='Committing selected changes')
                                with publication_steps.step('Push selected changes'):
                                    self.foreground_git(path, '-c', 'push.followTags=false', 'push', '--porcelain', '--recurse-submodules=check', '--', url, 'HEAD:' + ref,
                                                        phase='Pushing selected changes')
                                with publication_steps.step('Finalize repository publication'):
                                    self.event(path, 'published', 'selected changes and ahead commits pushed')
                                    self.fetch(path, url, ref, tracking)
                                    if parent:
                                        relative = path.relative_to(parent).as_posix()
                                        index = records(parent, 'ls-files', '--stage', '-z', '--', ':(literal)' + relative)[0].split('\t')[0].split()[1]
                                        old_rows = records(parent, 'ls-tree', '-z', 'HEAD', '--', ':(literal)' + relative)
                                        old = old_rows[0].split('\t')[0].split()[2] if old_rows else ''
                                        head = text(path, 'rev-parse', 'HEAD')
                                        if index not in (old, head): raise GitError('pre-existing staged child pointer differs; preserved for manual review')
                                        if self.fingerprint(parent) != self.snapshots[parent]: raise GitError('parent changed during child publication')
                                        self.foreground_git(parent, 'add', '--', ':(literal)' + relative)
                                        self.snapshots[parent] = self.fingerprint(parent)
                            except (ValueError, OSError) as error:
                                self.event(path, 'blocked', str(error))
                                if parent: self.blocked.add(parent)
                            finally:
                                report('Publishing repositories', completed + 1, len(self.order))
            with stages.step('Finalize publication'):
                self.report_parent_pointers()

    def run(self):
        configure(not self.args.json and not self.args.dry_run)
        try:
            if self.args.command == 'status': self.status()
            else:
                command = 'submodules publish' if getattr(self.args, 'scoped_publish', False) else self.args.command
                if self.output:
                    self.ui.emit()
                    if self.args.scoped_publish:
                        from inspection import context_header
                        context = context_header(self.args.report_base or self.root)
                        GitView(self.ui, self.view, self.args.full_paths).header(context)
                if not self.args.json: self.ui.heading('Git ' + command)
                if self.output:
                    if self.args.command == 'sync':
                        mode = 'Configured submodule branches' if self.args.remote else 'Pinned submodules'
                    else:
                        mode = 'Tracked and untracked changes' if self.args.all else 'Staged changes'
                    setup = [('Root', str(self.root) if self.args.full_paths else self.ui.path(self.root)), ('Mode', mode)]
                    if self.args.dry_run: setup.append(('Preview', 'Local only; no network or writes'))
                    self.output.fields_box(setup, styles={'Root': self.ui.resources.match_style('', kind='dir')[0]})
                if self.args.command == 'sync':
                    with sequence('Synchronize repositories', 2 if self.wiki and self.wiki.row and not self.wiki.only else 1,
                                  unit='repo', fresh_line=self.ui.stream) as roots:
                        with roots.step(self.root.name):
                            if self.wiki and self.wiki.only:
                                self.wiki.recheck()
                            self.sync(self.root)
                        if self.wiki and self.wiki.row and not self.wiki.only:
                            with roots.step('Wiki'):
                                if self.wiki.row['availability']=='available':
                                    if any(e['path']==str(self.root) and e['status'] in ('blocked','failed') for e in self.events):
                                        self.event(self.wiki.path,'blocked','Source synchronization failed; wiki skipped')
                                    else:
                                        try:self.wiki.recheck()
                                        except (ValueError,OSError) as error:self.event(self.wiki.path,'blocked',str(error))
                                        else:self.sync(self.wiki.path)
                                else: self.event(self.wiki.path,'skipped','Wiki unavailable; use dots wiki init')
                else: self.publish(fresh_line=self.ui.stream if not self.args.json else False)
                if self.args.json:
                    data = dict(schema=1, command=command, complete=not self.failed, dry_run=self.args.dry_run, events=self.events)
                    if self.scope_rows is not None:
                        data.update(base=str(self.root), selection=[row['path'] for row in self.scope_rows])
                    print(json.dumps(data, ensure_ascii=True))
                elif self.output:
                    if self.failed:
                        fields = [('Result', 'Incomplete'), ('Recovery', 'Completed work is retained. Resolve blockers and rerun.')]
                        if self.args.dry_run: fields[1] = ('Recovery', 'Resolve blockers and rerun. No changes were made.')
                        style = self.role('blocked')
                    elif any(event['status'] == 'cancelled' for event in self.events):
                        fields, style = [('Result', 'Cancelled'), ('Details', 'Nothing committed or pushed.')], '93'
                    elif self.args.dry_run:
                        fields, style = [('Result', 'Preview only; no changes made.'), ('Remote', 'Remote state was not fetched.')], '96'
                    else: fields, style = [('Result', 'Complete')], self.role('clean')
                    self.output.fields_box(fields, styles={'Result': style})
                elif self.failed: self.ui.emit('  Incomplete; completed work is retained. Resolve blockers and rerun.')
                elif self.args.dry_run: self.ui.emit('  Preview only; no changes made. Remote state was not fetched.')
                else: self.ui.emit('  Complete')
            return int(self.failed)
        finally:
            for path in reversed(self.locks): path.rmdir()


def main():
    from help_adapters import HelpArgumentParser
    parser = HelpArgumentParser(description=__doc__)
    view_arguments(parser)
    parser.add_argument('command', choices=['status', 'sync', 'publish', 'submodules-publish'])
    parser.add_argument('path', nargs='?')
    parser.add_argument('--all-submodules', action='store_true')
    parser.add_argument('-C', '--directory', default=os.environ.get('DOTS') or str(LIB.parents[1]))
    parser.add_argument('--config')
    parser.add_argument('--no-config', action='store_true')
    parser.add_argument('--no-wiki', action='store_true')
    parser.add_argument('--update-packages', action='store_true', help='refresh and include the current profile package manifest')
    parser.add_argument('--wiki-only', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('-m', '--message')
    for flag in ('json', 'full-paths', 'dry-run', 'all', 'yes', 'remote', 'init'): parser.add_argument('--' + flag, action='store_true')
    argv = sys.argv[1:]
    report_base = None
    if argv[:1] == ['--report-base'] and argv[2:3] == ['submodules-publish']:
        # Private named dispatch context, kept outside public argument parsing.
        report_base, argv = argv[1], argv[2:]
    args = parser.parse_intermixed_args(argv)
    args.report_base = report_base
    args.scoped_publish = args.command == 'submodules-publish'
    if args.update_packages and (args.command != 'publish' or args.wiki_only):
        parser.error('--update-packages requires root git publish, not a submodule or wiki-only action')
    if args.scoped_publish:
        args.command = 'publish'
        if bool(args.path is not None) == bool(args.all_submodules): parser.error('select one registered PATH or --all-submodules')
    elif args.path is not None or args.all_submodules:
        parser.error('PATH and --all-submodules require git submodules publish')
    if args.command != 'publish' and (args.all or args.yes or args.config or args.no_config or args.message): parser.error('publish options require publish')
    if args.command != 'sync' and (args.remote or args.init): parser.error('sync options require sync')
    if args.command == 'status' and args.dry_run: parser.error('status is already read-only')
    if not shutil.which('git'): raise GitError('Git is required')
    if any(name in os.environ for name in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_COMMON_DIR')): raise GitError('unset Git repository/index redirection variables')
    if args.command == 'publish' and not args.message:
        identity = os.environ.get('DOTS_PROFILE') or os.environ.get('HOSTNAME') or socket.gethostname()
        timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
        args.message = f'Sync via {identity} on {timestamp}'
    def interrupted(signum, frame):
        raise SystemExit(128 + signum)
    signal.signal(signal.SIGTERM, interrupted)
    if hasattr(signal, 'SIGBREAK'): signal.signal(signal.SIGBREAK, interrupted)
    workflow=Workflow(args)
    if args.wiki_only and (args.no_wiki or args.scoped_publish): parser.error('wiki-only scope conflicts with submodule/exclusion scope')
    if not args.no_wiki and not args.scoped_publish and (args.wiki_only or os.path.lexists(workflow.root/'.dots/wiki.json')
            or args.command == 'status' and workflow.root.name and workflow.root.with_name(workflow.root.name + '.wiki').is_dir()):
        from wiki_git import Companion
        workflow.wiki=Companion(workflow)
    return workflow.run()


if __name__ == '__main__':
    try: sys.exit(main())
    except UsageError as error:
        print('dots git: ' + str(error), file=sys.stderr); sys.exit(2)
    except (OSError, ValueError) as error:
        print('dots git: ' + str(error), file=sys.stderr); sys.exit(3)
    except KeyboardInterrupt: sys.exit(130)
