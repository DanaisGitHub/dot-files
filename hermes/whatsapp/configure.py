"""Executed as hermes in the running container. Input: JSON source line and verified binary."""
import json
import os
from pathlib import Path
import sys
import tempfile

from hermes_cli import config
from hermes_cli.mcp_config import _probe_single_server, validate_mcp_server_entry
from hermes_cli.plugins_state import _locked_plugin_state

os.umask(0o077)
root = Path('/opt/data/personal-mcp/whatsapp')
entry = {'command': sys.executable, 'args': [str(root / 'server.py')],
         'enabled': True, 'connect_timeout': 25, 'tools': {'prompts': False, 'resources': False}}
path = config.get_config_path()


def checked_config():
    raw = config.read_user_config_raw()
    if not raw or raw.get('mcp_servers', {}).get('whatsapp', entry) != entry:
        raise SystemExit('Check the existing Hermes config and WhatsApp entry before installing.')
    return raw


checked_config()
if validate_mcp_server_entry('whatsapp', entry):
    raise SystemExit('Hermes rejected the WhatsApp MCP entry.')
source = json.loads(sys.stdin.buffer.readline()).encode()
compile(source, 'server.py', 'exec')
binary = sys.stdin.buffer.read()
if not binary.startswith(b'\x7fELF'):
    raise SystemExit('Expected the Linux wacli binary.')
if root.resolve() != root or (root / 'store').is_symlink():
    raise SystemExit('Unexpected WhatsApp storage path.')
(root / 'store').mkdir(mode=0o700, parents=True, exist_ok=True)
for name, data, mode in [('wacli', binary, 0o700), ('server.py', source, 0o600)]:
    with tempfile.NamedTemporaryFile(dir=root, delete=False) as temp:
        temp.write(data)
        os.fchmod(temp.fileno(), mode)
    os.replace(temp.name, root / name)

tools = {name for name, _ in _probe_single_server('whatsapp', entry, connect_timeout=25)}
if not {'status', 'list_chats', 'search_messages', 'send_message'} <= tools:
    raise SystemExit('WhatsApp MCP discovery failed.')
with _locked_plugin_state(path), config._CONFIG_LOCK:
    raw = checked_config()
    servers = raw.setdefault('mcp_servers', {})
    if 'whatsapp' not in servers:
        servers['whatsapp'] = entry
        config.atomic_config_replace(path, raw)
print('Hermes WhatsApp MCP:', ', '.join(sorted(tools)))
