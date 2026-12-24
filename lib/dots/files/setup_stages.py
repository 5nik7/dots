"""Explicit preparation effects, kept separate from managed publication."""
import os
from pathlib import Path
import shutil
import sys
import tempfile
from progress import sequence, permanent_output

from transactions import Store, digest, private_directory

THEME_TOOLS = ('bash', 'flock', 'sync', 'sha256sum', 'mktemp', 'awk', 'cat', 'mkdir',
               'mv', 'rm', 'cp', 'ln', 'readlink', 'cmp', 'find', 'sort', 'tee', 'chmod', 'wc', 'stat', 'tr', 'rmdir', 'sed', 'grep')


def verify(guards):
    for path, expected in guards.items():
        if digest(path) != expected: raise ValueError('changed after preview: '+path)


class Preparation:
    def __init__(self, installation, args):
        self.installation, self.args = installation, args
        self.root, self.platform = installation.root, installation.platform
        sys.path.insert(0, str(self.root/'plugins/pkgs'))
        self.packages = dict(schema=1, groups=[])
        if args.package_document is not None:
            from pkgs_lib import manifests
            self.packages = manifests.validate(args.package_document)
            self.package_guard = manifests.guards(args.packages)
            installation.merge_plan([],self.package_guard.expected,label='package inputs')
        self.payloads = []
        self.downloads = None
        self.manager = None
        self.missing = []
        required = []
        self.anodize = None
        self.anodize_notice = None
        if 'anodize' in args.component and (self.root/'plugins/anodize/engine/go.mod').is_file():
            from setup_anodize import Build, MISSING_ENGINE
            build = Build(installation)
            if build.missing_verified_engine():
                implicit = getattr(args, 'implicit_components', False) and not getattr(args, 'save_choices', False)
                self.anodize_notice = ('skipped' if implicit else 'conflict', MISSING_ENGINE)
                if implicit:
                    args.component.remove('anodize')
            else:
                self.anodize = build
                self.anodize.offline = getattr(args, 'offline', False)
                required.append('go')
        theme_adapter = self.root/'lib/dots/themes'/('setup.py' if self.platform == 'windows' else 'setup.bash')
        if 'themes' in args.component and theme_adapter.is_file():
            if sys.version_info < (3, 11): raise ValueError('theme setup needs preinstalled Python 3.11 or newer')
            if self.platform != 'windows': required += list(THEME_TOOLS)
        if 'leaf' in args.component: required += ['git', 'cargo', 'rustc', 'cargo-clippy']
        self.required = required
        self.missing = [dict(tool=t, required=True) for t in required if not shutil.which(t)]
        self.module = self.platform == 'windows' and any(
            g['manager'] == 'winget' and 'windows' in g['platforms'] and any(p['enabled'] for p in g['packages'])
            for g in self.packages['groups'])
        self.leaf = None
        if 'leaf' in args.component:
            from setup_leaf import Build
            self.leaf = Build(installation)
        self.fonts = None
        self.temporary = None
        if 'fonts' in args.component:
            if sys.version_info < (3, 11):
                raise ValueError('font setup requires Python 3.11 or newer')
            from setup_fonts import Fonts
            self.fonts = Fonts(installation,args)
        self.outcomes = []
        self.results = {}
        self.record = installation.state/'setup-runs'/ (installation.transaction+'.json')

    def plan_install(self, installation, *, defer_theme=False):
        """Keep exclusions visible on both the initial and post-preparation plan."""
        if self.anodize_notice:
            status, reason = self.anodize_notice
            installation.item('dots:anodize:engine', status, reason=reason)
        installation.plan_install(self.args.component, self.args.resource, defer_theme=defer_theme)

    def select_tools(self):
        """Select shell integrations only when the chosen files include a startup entry."""
        from setup_dependencies import SHELL_TOOLS, manager_for, mappings
        from setup_download import RELEASES
        optional = []
        targets = getattr(self.installation, 'shell_targets', ())
        if targets:
            if self.platform != 'windows' and any(Path(path).name in ('.bashrc','.bash_profile','.zshenv','.zshrc') for path in targets):
                self.required.extend(['stat','readlink'])
            optional.extend(SHELL_TOOLS)
            if self.platform != 'windows':
                optional.append('tmux')
        if 'blastoff' in self.args.component and (self.root/'config/blastoff/themes/dots.toml').is_file():
            optional.append('starship')
        missing = [tool for tool in dict.fromkeys(self.required + optional) if not shutil.which(tool)]
        if not missing:
            self.missing = []
            return
        self.manager = manager_for(self.platform)
        names = mappings(self.manager, self.platform, THEME_TOOLS)
        self.missing = [dict(tool=tool, required=tool in self.required, package=names.get(tool),
                             upstream=RELEASES[tool][0] if self.platform != 'termux' and tool in RELEASES else None,
                             reason='' if tool in names else 'no supported package mapping') for tool in missing]

        if self.manager == 'winget' and self.args.with_dependencies and not getattr(self.args, 'offline', False):
            self.module |= any(r['package'] for r in self.missing)

    def fallback(self, row):
        from setup_dependencies import ALTERNATES
        from setup_download import candidate, stage
        from transactions import exists
        tool = row['tool']
        target = Path(os.environ.get('HOME') or Path.home())/'.local/bin'/(tool+('.exe' if self.platform == 'windows' else ''))
        self.installation.guard(target)
        if exists(target):
            return 'existing destination preserved'
        alternate = ALTERNATES.get(tool)
        source = shutil.which(alternate) if alternate and self.platform != 'windows' else None
        if source:
            self.payloads.append((tool, target, dict(link=os.path.abspath(source))))
            return 'native command '+alternate
        if not row['upstream']:
            return 'no supported release'
        try:
            asset = candidate(tool, self.platform)
        except (OSError, ValueError, KeyError, TypeError):
            asset = None
        if not asset:
            return 'no verified native release available'
        from install import approve
        label = 'Download '+asset['url']+' ('+str(asset['size'])+' bytes, SHA-256 '+asset['sha256']+') to '+str(target)+'?'
        if not approve(self.args, label):
            return 'download declined'
        source = stage(asset, self.tool_staging())
        self.installation.guard(source)
        self.payloads.append((tool, target, dict(source=source)))
        self.save_outcome('download', 'verified', asset=asset, target=str(target))
        return 'verified upstream download'

    def tool_staging(self):
        if self.downloads is None:
            staging = self.installation.state/'setup-staging'
            private_directory(staging)
            self.downloads = tempfile.TemporaryDirectory(prefix='tools-', dir=staging)
        return Path(self.downloads.name)

    def theme_tools(self, installation):
        # A freshly installed batcat or a verified bat payload must be visible
        # to the inactive theme build before we publish the user-facing path.
        for name, _, payload in self.payloads:
            if name == 'bat' and 'themes' in self.args.component:
                staging = self.tool_staging()
                if 'link' in payload:
                    (staging/'bat').symlink_to(payload['link'])
                installation.theme_environment['PATH'] = str(staging)+os.pathsep+os.environ.get('PATH', '')

    def dependencies(self):
        from setup_dependencies import available, refresh_native, ALTERNATES
        rows = self.missing
        allowed = self.args.with_dependencies and not getattr(self.args, 'offline', False)
        names = set()
        excluded = []
        if allowed and self.manager:
            from pkgs_lib.common import config
            from pkgs_lib.policies import selected
            permitted, excluded = selected(config(), self.manager,
                {r['package'] for r in rows if r['package']}, explicit=False)
            mapped = {r['package'] for r in rows if r['package'] in permitted and
                      not (r['tool'] in ALTERNATES and shutil.which(ALTERNATES[r['tool']]))}
            names = available(self.manager, mapped)
        blocked = [r['tool'] for r in rows if r['required'] and r['package'] not in names]
        if blocked:
            raise ValueError('missing prerequisites: '+', '.join(blocked)+
                             '. Install them explicitly or enable --with-dependencies with a supported manager.')
        if names:
            group = dict(manager=self.manager, scope='user' if self.manager == 'winget' else 'system',
                         platforms=[self.platform], packages=[dict(name=name) for name in sorted(names)])
            self.packages_stage(dict(schema=1, groups=[group]), 'dependencies')
            refresh_native(self.root)
        for row in rows:
            tool = row['tool']
            if shutil.which(tool):
                continue
            if row['required']:
                raise ValueError(tool+' unavailable after dependency installation. Refresh PATH and retry.')
            # Never bypass manager exclusions with a second acquisition channel.
            if not allowed:
                reason = 'acquisition disabled'
            elif row['package'] in excluded:
                reason = 'skipped by package policy'
            elif row['package'] in names:
                reason = 'unavailable after package selection'
                if tool in ALTERNATES and shutil.which(ALTERNATES[tool]):
                    reason = self.fallback(row)
            else:
                reason = self.fallback(row)
            prepared = any(name == tool for name, _, _ in self.payloads)
            self.save_outcome('shell-tool', 'prepared' if prepared else 'native-fallback',
                              changed=False, tool=tool, reason=reason)
            if not self.args.json:
                from catalog import Presentation
                with permanent_output():
                    Presentation(sys.stderr).detail(tool, reason if prepared else reason+' · use native shell behavior')

    @property
    def deferred_theme(self):
        return 'themes' in self.args.component and any(r['tool'] in THEME_TOOLS for r in self.missing)

    def close(self):
        if self.downloads is not None:
            self.downloads.cleanup()
        if self.temporary is not None:
            self.temporary.cleanup()
            self.temporary = None

    def preview(self):
        rows = []
        if self.missing: rows.append(dict(stage='dependencies', enabled=self.args.with_dependencies and not getattr(self.args, 'offline', False), manager=self.manager, requirements=self.missing))
        if self.module: rows.append(dict(stage='winget-module', enabled=self.args.with_dependencies,
            detail='Use installed Microsoft.WinGet.Client; if missing, explicitly install version 1.29.380 for CurrentUser. No provider or trust changes.'))
        if 'packages' in self.args.component: rows.append(dict(stage='packages', manifest=self.packages))
        for name in ('leaf', 'fonts', 'themes', 'anodize', 'blastoff'):
            if name == 'anodize' and self.anodize_notice: continue
            if name in self.args.component:
                row = dict(stage=name, status='prepare after approval')
                if name == 'anodize' and self.anodize:
                    row['detail'] = 'Go '+self.anodize.minimum+' or newer is required for Anodize'
                rows.append(row)
        if self.fonts:
            next(r for r in rows if r['stage']=='fonts')['selections'] = self.fonts.preview()
        return rows

    def save_outcome(self, stage, status, *, changed=True, **details):
        self.outcomes.append(dict(stage=stage, status=status, **details))
        if not changed and not self.record.exists(): return
        Store(self.installation.state).apply('setup-preparation', [dict(path=str(self.record),
            data=dict(schema=1, root=str(self.root), platform=self.platform, stages=self.outcomes))],
            {str(self.record):digest(self.record)}, retain=True)

    def packages_stage(self, document, label):
        with sequence(label, 2) as phases:
            from package_setup import Stage
            stage = Stage(self.root, document=document, json_output=self.args.json)
            if not self.args.json:
                with permanent_output(): stage.preview()
            with phases.step('Apply '+label):
                result = stage.apply()
            with phases.step('Record '+label):
                self.results[label] = result
                self.save_outcome(label, result['status'], result=result,
                    changed=result['status'] != 'complete' or any(g['status']=='complete' for g in result['groups']))
            if result['status'] != 'complete':
                raise ValueError(label+' incomplete; completed external changes remain. Record: '+str(self.record))
            return result

    def run(self):
        count = sum(bool(value) for value in (self.module, self.missing, 'packages' in self.args.component, self.leaf, self.anodize))
        with sequence('Acquire setup components', count, unit='component') as phases:
            verify(self.installation.guards)
            try:
                if getattr(self.args, 'offline', False) and (self.module or 'packages' in self.args.component or self.leaf or self.fonts):
                    raise ValueError('offline setup cannot acquire dependencies, packages, fonts or Leaf; deselect these preparation steps')
                if self.anodize and shutil.which('go'):
                    self.anodize.toolchain()
                if self.module:
                    with phases.step('WinGet module'):
                        from pkgs_lib.winget import bridge, bridge_command
                        capability = bridge('capabilities')
                        if capability.get('missing'):
                            if not self.args.with_dependencies: raise ValueError('Microsoft.WinGet.Client is required; select --with-dependencies to approve its current-user installation')
                            from pkgs_lib.common import run
                            run(bridge_command('install-module'))
                            bridge('capabilities')
                            self.save_outcome('winget-module', 'complete')
                if self.missing:
                    with phases.step('Dependencies'):
                        self.dependencies()
                if self.anodize and any(row['tool'] == 'go' for row in self.missing):
                    self.anodize.toolchain()
                if 'packages' in self.args.component:
                    with phases.step('Packages'):
                        self.packages_stage(self.packages, 'packages')
                        from setup_dependencies import refresh_native
                        refresh_native(self.root)
                if self.leaf:
                    with phases.step('Leaf'):
                        result = self.leaf.prepare()
                        self.save_outcome('leaf', 'complete', result=result, changed=not result['reused'])
                if self.anodize:
                    with phases.step('Anodize'):
                        result = self.anodize.prepare()
                        self.save_outcome('anodize', 'complete', result=result, changed=not result['reused'])
                verify(self.installation.guards)
            except Exception as error:
                phases.cancel()
                self.save_outcome('preparation', 'failed', reason=str(error))
                raise

    def finish(self, installation):
        """Optional payload owners append their final operations here."""
        verify(installation.guards)
        for name, target, payload in self.payloads:
            installation.add('dots:shell-tool:'+name, target, **payload)
        if self.leaf: self.leaf.publish(installation)
        if self.anodize: self.anodize.publish(installation)
        if 'blastoff' in self.args.component:
            from setup_starship import plan as starship_plan
            starship_plan(installation)
        if self.fonts:
            staging = installation.state/'setup-staging'
            private_directory(staging)
            self.temporary = tempfile.TemporaryDirectory(prefix='fonts-',dir=staging)
            self.fonts.installation = installation
            result = self.fonts.prepare(self.temporary.name)
            self.fonts.publish(installation)
            self.save_outcome('fonts','prepared',result=result,changed=bool(result['operations']))
