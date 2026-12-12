#!/usr/bin/env python3
"""Provision the opt-in VPS stack as the owner of the rootless Docker context."""
import argparse
from getpass import getpass
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
PRIVATE = Path.home() / '.local/share/personal-mcp'
BIN = Path.home() / '.local/bin'
DOCKER = ['docker', '--context', 'rootless']


def run(*command, **kwargs):
    return subprocess.run(command, cwd=HERE, check=True, text=True, **kwargs)


def output(*command):
    return run(*command, stdout=subprocess.PIPE).stdout.strip()


def install_file(path, text, mode=0o600):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.is_symlink():
        raise SystemExit(f'Refusing to replace symlink: {path}')
    if path.exists() and path.read_text() != text:
        backup = path.with_name(path.name + '.previous')
        shutil.copyfile(path, backup)
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False) as f:
        f.write(text)
        os.fchmod(f.fileno(), mode)
    os.replace(f.name, path)


def github_relay():
    path = PRIVATE / 'github.env'
    if not path.exists():
        token = output('gh', 'auth', 'token', '--hostname', 'github.com')
        if not re.fullmatch('[a-zA-Z0-9_-]+', token):
            raise SystemExit('Sign in using gh auth login first.')
        with path.open('x') as f:
            f.write(f'GH_OAUTH={token}\nRELAY_KEY={secrets.token_hex(32)}\n')
    if path.is_symlink() or path.stat().st_mode & 0o077:
        raise SystemExit(f'Expected a private file with mode 0600: {path}')
    fields = dict(line.split('=', 1) for line in path.read_text().splitlines() if line)
    if not fields.get('GH_OAUTH') or not re.fullmatch('[a-f0-9]{64}', fields.get('RELAY_KEY', '')):
        raise SystemExit('Invalid GitHub relay settings.')
    return fields['RELAY_KEY']


def endpoint(label):
    value = getpass(f'{label} full HTTPS MCP URL (hidden): ').strip()
    url = urlsplit(value)
    if (url.scheme != 'https' or not url.hostname or url.username is not None
            or url.query or url.fragment or any(c.isspace() for c in value)):
        raise SystemExit('Expected an HTTPS endpoint without credentials or query parameters.')
    return value


def payload():
    return {
        'config': (HERE / 'config.example.yaml').read_text(),
        'sources': {name: (HERE / 'mcp' / name).read_text()
                    for name in ('accounts.py', 'catalog.py', 'music.py')},
    }


def bootstrap(image, data, *, test=False):
    storage = ['--tmpfs', '/opt/data:mode=0700'] if test else ['-v', 'hermes-data:/opt/data']
    run(*DOCKER, 'run', '--rm', '-i', '--network', 'none', *storage, '-w', '/opt/hermes',
        '--entrypoint', '/opt/hermes/.venv/bin/python', image, '-c',
        (HERE / 'bootstrap.py').read_text(), input=json.dumps(data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--test', action='store_true', help='validate with fake settings on a disposable filesystem')
    parser.add_argument('--github', action='store_true', help='create a private MCP proxy using this user’s gh login')
    parser.add_argument('--nextcloud', action='store_true', help='prompt for a self-hosted Nextcloud MCP URL')
    parser.add_argument('--affine', action='store_true', help='prompt for the workspace MCP URL and bearer token')
    args = parser.parse_args()
    os.umask(0o077)
    if 'name=rootless' not in json.loads(output(*DOCKER, 'info', '--format', '{{json .SecurityOptions}}')):
        parser.error('The rootless Docker context is required.')
    image = output(*DOCKER, 'compose', 'config', '--images', 'hermes')
    data = payload()
    if args.test:
        data.update(test=True, nextcloud='https://cloud.example.org/mcp',
                    affine='https://notes.example.org/mcp', affine_token=secrets.token_hex(),
                    github=secrets.token_hex())
        bootstrap(image, data, test=True)
        return

    # Never adopt a pre-existing, independently managed gateway or proxy.
    for line in output(*DOCKER, 'ps', '-a', '--format',
                       '{{.Names}}:{{.Label "com.docker.compose.project"}}').splitlines():
        name, _, project = line.partition(':')
        if name in ('hermes', 'hermes-github') and project != 'hermes-vps':
            parser.error(f'{name} is managed outside this Compose project. Leave the existing installation in place.')
    PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    if args.nextcloud:
        data['nextcloud'] = endpoint('Nextcloud')
    if args.affine:
        data['affine'] = endpoint('AFFiNE')
        data['affine_token'] = getpass('AFFiNE bearer token (hidden): ').strip()
        if not data['affine_token']:
            parser.error('AFFiNE needs a token.')
    if args.github:
        data['github'] = github_relay()
    run(*DOCKER, 'volume', 'create', 'hermes-data')
    bootstrap(image, data)
    if args.nextcloud:
        install_file(PRIVATE / 'nextcloud-host', urlsplit(data['nextcloud']).netloc)
    install_file(PRIVATE / 'catalog.py', data['sources']['catalog.py'])
    install_file(BIN / 'mcp-connect', (HERE / 'mcp/mcp-connect').read_text(), 0o700)
    install_file(BIN / 'opencode-phone', (HERE / 'phone/opencode-phone').read_text(), 0o700)
    services = ['hermes'] + (['github'] if args.github else [])
    run(*DOCKER, 'compose', 'up', '-d', *services)
    print('Next: sign in to Codex, then run ~/.local/bin/mcp-connect terminal (see hermes/README.md).')
    for name in ('github', 'affine'):
        if name in data:
            print(f'After startup: ~/.local/bin/mcp-connect check {name}')


if __name__ == '__main__':
    main()
