"""Export the committed Dots scheme through Wal's native template renderer."""
import shutil
import subprocess

from pywal_scheme import read_scheme

IMPORT_ONLY = 'pywal16-current is import-only and reads its colors from the Wal cache'


def scheme_path(generation):
    path = generation / 'pywal.json'
    try:
        read_scheme(path)
    except FileNotFoundError:
        raise ValueError('published Pywal scheme is missing; run dots theme refresh') from None
    return path


def describe(generation, identity):
    if identity == 'pywal16-current':
        return IMPORT_ONLY
    return 'Published Pywal colorscheme at ' + str(scheme_path(generation))


def apply(generation, identity):
    if identity == 'pywal16-current':
        return {'status': 'skipped', 'detail': IMPORT_ONLY}
    path = scheme_path(generation)
    wal = shutil.which('wal')
    if not wal:
        return {'status': 'skipped', 'detail': 'missing optional app: wal'}
    result = subprocess.run([wal, '-n', '-q', '-s', '-t', '-e', '-f', str(path)],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if result.returncode:
        raise ValueError('wal exited with status ' + str(result.returncode))
    return {'status': 'success', 'detail': 'Rendered Pywal templates'}
