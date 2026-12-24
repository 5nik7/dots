"""Owned, source-bound Anodize build preparation; publication stays journaled."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from catalog import read_json
from file_platform import check_object
from transactions import digest, parents_safe, private_directory


MISSING_ENGINE = ('The previously verified Anodize engine is missing from the Windows build cache. '
                  'Check Windows Security protection history for a possible quarantine. '
                  'Leave Anodize unselected to continue with other components.')


class Build:
    def __init__(self, installation):
        self.installation = installation
        self.source = installation.root/'plugins/anodize/engine'
        self.inputs = sorted(p for p in self.source.rglob('*')
                             if '.build' not in p.parts and '.git' not in p.parts
                             and p.is_file() and (p.suffix == '.go' or p.name in ('go.mod', 'go.sum')
                                                  or p == self.source/'modes.json'))
        signature = hashlib.sha256()
        for path in self.inputs:
            if path.is_symlink(): raise ValueError('Anodize source must be regular: '+str(path))
            installation.guard(path)
            signature.update(str(path.relative_to(self.source)).encode()+b'\0'+digest(path).encode())
        self.identity = signature.hexdigest()
        self.minimum = re.search(r'(?m)^go ([0-9.]+)$', (self.source/'go.mod').read_text())[1]
        self.destination = self.source/'.build'/('anodize-engine.exe' if installation.platform == 'windows' else 'anodize-engine')
        self.cache = installation.state/'setup-builds/anodize'/self.identity
        self.binary = self.cache/self.destination.name
        self.record = self.cache/'verified.json'
        self.artifact = None
        self.expected = None

    def missing_verified_engine(self):
        """A vanished verified Windows executable is different from a cold build."""
        if self.installation.platform != 'windows':
            return False
        parents_safe(self.record)
        for path in (self.binary, self.record):
            check_object(path)
            if path.is_symlink() or (path.exists() and not path.is_file()):
                raise ValueError('Anodize build cache entries must be regular files')
        if self.binary.exists() or not self.record.exists():
            return False
        record = read_json(self.record, max_bytes=4096)
        if (record.get('source') != self.identity or not isinstance(record.get('toolchain'), str)
                or not isinstance(record.get('binary'), str)
                or not re.fullmatch('[0-9a-f]{64}', record['binary'])):
            raise ValueError('invalid Anodize verification record')
        return True

    def toolchain(self):
        go = shutil.which('go')
        if not go: raise ValueError('Anodize requires Go '+self.minimum+' or newer')
        env = dict(os.environ, GOTOOLCHAIN='local', GOENV='off', GOWORK='off', GOFLAGS='')
        for key in ('GOOS', 'GOARCH', 'GOROOT'):
            env.pop(key, None)
        version = subprocess.run([go, 'version'], env=env, capture_output=True, text=True, timeout=20, check=True).stdout
        match = re.search(r'go(\d+)\.(\d+)(?:\.(\d+))?', version)
        minimum = tuple(int(v) for v in (self.minimum.split('.')+['0','0'])[:3])
        if not match or tuple(int(v or 0) for v in match.groups()) < minimum:
            raise ValueError('installed Go is older than Anodize go.mod requirement '+self.minimum+'. Upgrade Go or deselect Anodize in the wizard.')
        return go, version

    def prepare(self):
        # Recheck after approval. A security product may have removed the
        # cached build while the user was reviewing an otherwise valid plan.
        if self.missing_verified_engine():
            raise ValueError(MISSING_ENGINE)
        go, version = self.toolchain()
        root = self.cache
        private_directory(root)
        env = dict(os.environ, GOTOOLCHAIN='local', GOENV='off', GOWORK='off', GOFLAGS='',
                   GOPATH=str(root/'go'), GOCACHE=str(root/'cache'), GOMODCACHE=str(root/'modules'))
        for key in ('GOOS', 'GOARCH', 'GOROOT', 'GOPROXY', 'GOSUMDB'):
            env.pop(key, None)
        if getattr(self, 'offline', False): env.update(GOPROXY='off', GOSUMDB='off')
        binary, record = self.binary, self.record
        if binary.is_file() and not binary.is_symlink() and record.is_file() and not record.is_symlink():
            expected = digest(binary)
            if read_json(record, max_bytes=4096) == dict(schema=1, source=self.identity, binary=expected, toolchain=version.strip()):
                self.artifact = binary
                self.expected = expected
                return dict(reused=True, source=self.identity)
        with tempfile.TemporaryDirectory(prefix='work-', dir=root) as work:
            work = Path(work)
            for source in self.inputs:
                target = work/source.relative_to(self.source)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
            for args in (['test', './...'], ['build', '-trimpath', '-o', str(work/self.destination.name), './cmd/anodize-engine']):
                subprocess.run([go, *args], cwd=work, env=env, stdout=__import__('sys').stderr,
                               stderr=__import__('sys').stderr, check=True, timeout=600)
            from setup_stages import verify
            verify(self.installation.guards)
            staged = work/self.destination.name
            from transactions import Store
            self.expected = digest(staged)
            Store(self.installation.state).apply('prepare-anodize', [dict(path=str(binary), source=str(staged)),
                dict(path=str(record), data=dict(schema=1, source=self.identity, binary=self.expected, toolchain=version.strip()))],
                {str(binary):digest(binary), str(record):digest(record), str(staged):self.expected})
        self.artifact = binary
        return dict(reused=False, source=self.identity)

    def publish(self, installation):
        if self.artifact is None: raise ValueError('Anodize artifact was not verified')
        if self.missing_verified_engine(): raise ValueError(MISSING_ENGINE)
        installation.add('dots:anodize:engine', self.destination, source=self.artifact)
        if installation.guards[str(self.artifact)] != self.expected:
            raise ValueError('Anodize engine changed after verification')
