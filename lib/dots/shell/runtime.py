"""Data-only settings and palette readers for Nushell and Xonsh."""
from pathlib import Path
import os
import re


def paths(root, env=None):
    """Use the filesystem adapter's native roots for all data-only shells."""
    from files.file_platform import config_root, state_root
    env = os.environ if env is None else env
    return dict(config=str(config_root(env) / 'dots/config.env'),
                state=str(state_root(env)),
                theme_command=str(Path(root) / 'bin' / ('theme.ps1' if os.name == 'nt' else 'theme')))


def settings(root, env, selected=None, *, shell_paths=None):
    """Resolve native overrides using the same literal readers as Config."""
    from profile_config import read_env, schema, settings as profile_settings, validate_settings
    config = Path(env.get('DOTS_CONFIG_FILE') or (shell_paths or paths(root, env))['config'])
    if not config.is_absolute():
        raise ValueError('dots: DOTS_CONFIG_FILE must be absolute')
    kinds = schema(root)
    values = {key: default for key, (_, default, _) in kinds.items()}
    origins = dict.fromkeys(kinds, 'default')
    for key, value in read_env(config, kinds=kinds).items():
        values[key], origins[key] = value, 'config'
    if not env.get('DOTS_CONFIG_FILE'):
        if selected is None:
            from platform_info import detect
            from profiles import resolve
            selected = resolve(root, detect(env=env))
        if selected['layers']:
            config = Path(selected['layers'][-1]['root']) / 'config.json'
        for key, row in profile_settings(root, selected, kinds=kinds).items():
            if key in kinds:
                values[key], origins[key] = row['value'], row['source']
    for key in kinds:
        if env.get(key):
            values[key], origins[key] = str(env[key]), 'environment'
    validate_settings(values, kinds=kinds)
    return values, origins, str(config)


def palette(state):
    marker = Path(state) / 'themes/current'
    if not marker.exists():
        return None
    generation = marker.read_text().strip()
    if not re.fullmatch(r'g\.[a-zA-Z0-9]+', generation):
        raise ValueError('dots: invalid theme generation')
    data = {'@theme': {}, '@palette': {}, '@role': {}}
    for line in (Path(state) / 'themes/generations' / generation / 'shell.tsv').read_text().splitlines():
        name, key, value = line.split('\t')
        if not re.fullmatch(r'(?:@theme|@palette|@role|[a-z_][a-zA-Z0-9_]*)', name) or not re.fullmatch(r'[a-zA-Z0-9_-]+', key):
            raise ValueError('dots: invalid palette data')
        data.setdefault(name, {})[key] = value
    if not data['@theme'].get('id'):
        raise ValueError('dots: missing theme identity')
    return generation, data
