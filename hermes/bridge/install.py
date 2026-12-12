"""Install the private host → Docker relay and main-profile OpenCode MCP."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import urlsplit

from host import CONFIG, ROOT, save

HERE = Path(__file__).resolve().parent
TARGET = '/opt/data/opencode-bridge'
UNIT = Path.home() / '.config/systemd/user/hermes-opencode.service'
SERVICE = """[Unit]
Description=Hermes read-only OpenCode relay
After=docker.service
Wants=docker.service

[Service]
ExecStart=/usr/bin/python3 %h/.local/share/hermes-opencode/host.py
UMask=0077
Restart=always
RestartSec=5

[Install]
WantedBy=default.target
"""


def run(*cmd, **kwargs):
    subprocess.run(cmd, check=True, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--web', help='OpenCode HTTPS origin on your tailnet')
    parser.add_argument('--project', action='append', default=[], metavar='NAME=PATH')
    opts = parser.parse_args()
    os.umask(0o077)
    os.environ.setdefault('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}')
    settings = json.loads(CONFIG.read_text()) if CONFIG.exists() else {'projects': {}}
    docker = shutil.which('docker')
    oc = shutil.which('opencode')
    if not docker or not oc:
        parser.error('Install Docker and OpenCode V2 on the host first.')
    url = (opts.web or settings.get('web') or subprocess.check_output([oc, 'service', 'status'],
                                                                      text=True).strip()).rstrip('/')
    origin = urlsplit(url)
    if (not origin.hostname or origin.username or origin.password or origin.query or origin.fragment
            or origin.path or not (origin.scheme == 'https' or
                                   (origin.scheme == 'http' and origin.hostname == '127.0.0.1'))):
        parser.error('Use a bare HTTPS origin or the local OpenCode address.')
    settings.update(docker=docker, opencode=oc, web=url)
    for spec in opts.project:
        name, _, folder = spec.partition('=')
        if not re.fullmatch('[a-zA-Z0-9_-]{1,40}', name) or not folder:
            parser.error('Expected NAME=PATH')
        path = Path(folder).expanduser().resolve(strict=True)
        if not path.is_dir() or path in (Path('/'), Path.home()):
            parser.error('Choose a specific project directory.')
        settings['projects'][name] = str(path)
    if not settings['projects']:
        settings['projects']['hermes'] = str(HERE.parent)
    if UNIT.exists() and UNIT.read_text() != SERVICE:
        parser.error(f'Existing service differs: {UNIT}')
    dc = [docker, '--context', 'rootless', 'exec', '-i', '-u', 'hermes', '-w', '/opt/hermes', 'hermes']
    py = [*dc, '/opt/hermes/.venv/bin/python']
    run(*py, '-', input=b'from gateway.status import read_runtime_status\n'
        b'if (read_runtime_status() or {}).get("active_agents"): raise SystemExit("Hermes is busy")\n')
    run(*dc, 'mkdir', '-p', '-m', '700', TARGET)
    run(*py, '-c', 'import os,sys,tempfile\n'
        'with tempfile.NamedTemporaryFile(dir=sys.argv[1],delete=False) as t:\n'
        '    t.write(sys.stdin.buffer.read())\n'
        'os.replace(t.name, sys.argv[1]+"/client.py")', TARGET, input=(HERE / 'client.py').read_bytes())
    ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
    shutil.copyfile(HERE / 'host.py', ROOT / 'host.py')
    save(CONFIG, settings)
    UNIT.parent.mkdir(parents=True, exist_ok=True)
    UNIT.write_text(SERVICE)
    run('systemctl', '--user', 'daemon-reload')
    run('systemctl', '--user', 'enable', UNIT.name)
    run('systemctl', '--user', 'restart', UNIT.name)
    run(*py, '-', input=(HERE / 'configure.py').read_bytes())
    print('Planning projects:', ', '.join(settings['projects']))


if __name__ == '__main__':
    main()
