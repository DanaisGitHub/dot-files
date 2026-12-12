"""Install shared WhatsApp tools on an existing rootless Hermes VPS."""
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import urllib.request

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from install import BIN, DOCKER, PRIVATE, install_file, output

VERSION = '0.28.0'
SHA256 = {
    'amd64': 'cda688e7381c047c7cb2d4ad1dcedb8f52c91ad3086ea8a5f3a7a2ba77f01e1d',
    'arm64': '3cd1781b70980b78e0f1086b11fed28db6193311870ccf1118520a6d87ee1521',
}
OVERLAY = Path.home() / '.opencode/opencode.json'
EXEC = [shutil.which('docker') or 'docker', '--context', 'rootless', 'exec', '-i',
        '-u', 'hermes', '-w', '/opt/hermes', 'hermes', '/opt/hermes/.venv/bin/python']


def download(arch):
    if arch not in SHA256:
        raise SystemExit('Supported Docker platforms: Linux/amd64 and Linux/arm64.')
    url = (f'https://github.com/openclaw/wacli/releases/download/v{VERSION}/'
           f'wacli_{VERSION}_linux_{arch}.tar.gz')
    with urllib.request.urlopen(url, timeout=60) as response:
        archive = response.read()
    if hashlib.sha256(archive).hexdigest() != SHA256[arch]:
        raise SystemExit('wacli archive checksum mismatch.')
    with tarfile.open(fileobj=io.BytesIO(archive), mode='r:gz') as tar:
        return tar.extractfile('./wacli').read()


def main():
    os.umask(0o077)
    if 'name=rootless' not in json.loads(output(*DOCKER, 'info', '--format', '{{json .SecurityOptions}}')):
        raise SystemExit('Expected a rootless Docker daemon.')
    container = json.loads(output(*DOCKER, 'inspect', 'hermes'))[0]
    if not container['State']['Running'] or not any(
            m.get('Name') == 'hermes-data' and m['Destination'] == '/opt/data' for m in container['Mounts']):
        raise SystemExit('Start Hermes with the hermes-data volume first.')
    output(*DOCKER, 'compose', '-f', str(HERE / 'compose.yaml'), 'config', '--quiet')
    entry = {'type': 'local', 'protocol': 'legacy', 'timeout': {'startup': 45000},
             'command': EXEC + ['/opt/data/personal-mcp/whatsapp/server.py']}
    original = OVERLAY.read_text() if OVERLAY.exists() else '{}'
    config = json.loads(original)
    servers = config.setdefault('mcp', {}).setdefault('servers', {})
    if OVERLAY.is_symlink() or servers.get('whatsapp', entry) != entry:
        raise SystemExit('Check the existing OpenCode overlay before installing WhatsApp.')

    arch = output(*DOCKER, 'image', 'inspect', '--format', '{{.Architecture}}', container['Image'])
    binary = download(arch)
    source = json.dumps((HERE / 'server.py').read_text()).encode()
    subprocess.run([*EXEC, '-c', (HERE / 'configure.py').read_text()],
                   input=source + b'\n' + binary, check=True)
    install_file(PRIVATE / 'whatsapp.yaml', (HERE / 'compose.yaml').read_text())
    install_file(BIN / 'whatsapp-link', (HERE / 'whatsapp-link').read_text(), 0o700)
    if 'whatsapp' not in servers:
        if (OVERLAY.read_text() if OVERLAY.exists() else '{}') != original:
            raise SystemExit('OpenCode overlay changed during installation. Re-run setup.')
        servers['whatsapp'] = entry
        install_file(OVERLAY, json.dumps(config, indent=2, ensure_ascii=False) + '\n')
    print('OpenCode WhatsApp MCP installed. Link once with ~/.local/bin/whatsapp-link.')


if __name__ == '__main__':
    main()
