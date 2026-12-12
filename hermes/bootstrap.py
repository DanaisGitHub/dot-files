"""Runs inside the pinned image, with configuration and source received via stdin."""
import json
import os
from pathlib import Path
import pwd
import sys
import tempfile

HOME = Path('/opt/data')
ROOT = HOME / 'personal-mcp'
os.umask(0o077)
user = pwd.getpwnam('hermes')
os.chown(HOME, user.pw_uid, user.pw_gid)
os.setgroups([])
os.setgid(user.pw_gid)
os.setuid(user.pw_uid)
os.environ.update(HOME=str(HOME), HERMES_HOME=str(HOME))
ROOT.mkdir(mode=0o700, exist_ok=True)
data = json.load(sys.stdin)
for name in ('catalog.py', 'accounts.py', 'music.py'):
    source = data['sources'][name]
    compile(source, name, 'exec')
    with tempfile.NamedTemporaryFile('w', dir=ROOT, delete=False) as f:
        f.write(source)
    os.replace(f.name, ROOT / name)

sys.path.insert(0, str(ROOT))
import catalog
from hermes_cli import config
from hermes_cli.mcp_config import _save_bearer_auth_token, validate_mcp_server_entry
from hermes_cli.plugins_state import _locked_plugin_state


def provision():
    defaults = config.yaml.safe_load(data['config'])
    entries = defaults.pop('mcp_servers')
    entries.update({name: catalog.entry(name) for name in catalog.SERVICES})
    for name in ('gmail', 'google-calendar', 'google-drive', 'spotify'):
        args = [str(ROOT / 'music.py')] if name == 'spotify' else [str(ROOT / 'accounts.py'), 'serve', name]
        entries[name] = {'command': sys.executable, 'args': args, 'enabled': False, 'connect_timeout': 25}
    if 'nextcloud' in data:
        entries['nextcloud'] = {
            'url': data['nextcloud'], 'auth': 'oauth', 'enabled': False,
            'oauth': {'timeout': 360, 'redirect_port': 27890, 'scope': (
                'openid profile email offline_access calendar.read calendar.write collectives.read '
                'collectives.write contacts.read contacts.write cookbook.read cookbook.write '
                'deck.read deck.write files.read files.write mail.read mail.send mail.write '
                'news.read notes.read notes.write sharing.write shopping_list.read shopping_list.write '
                'tables.read tables.write talk.read talk.write todo.read todo.write')}}
    credentials = {}
    if 'affine' in data:
        credentials['affine'] = (data['affine'], data['affine_token'])
    if 'github' in data:
        credentials['github'] = ('http://hermes-github:8080/mcp/', data['github'])
    path = config.get_config_path()
    with _locked_plugin_state(path), config._CONFIG_LOCK:
        raw = config.read_user_config_raw() if path.exists() else defaults
        if not raw:
            raise SystemExit('Check the existing config.yaml before installing.')
        servers = raw.setdefault('mcp_servers', {})
        for name, (url, _) in credentials.items():
            entries[name] = {'url': url, 'headers': {'Authorization': f'Bearer ${{MCP_{name.upper()}_API_KEY}}'}}
        for name, entry in entries.items():
            if validate_mcp_server_entry(name, entry):
                raise SystemExit(f'Invalid MCP entry: {name}')
            if name in servers and name in (*credentials, 'nextcloud') and servers[name].get('url') != entry['url']:
                raise SystemExit(f'Existing {name} endpoint differs; refusing to replace it.')
        for name, (_, secret) in credentials.items():
            if name in servers and servers[name].get('headers') != entries[name]['headers']:
                raise SystemExit(f'Existing {name} authorization differs.')
            _save_bearer_auth_token(name, secret)
        added = entries.keys() - servers.keys()
        if added:
            servers.update({k: v for k, v in entries.items() if k in added})
            config.atomic_config_replace(path, raw)
    print(f'Added {len(added)} MCP entries; {len(servers)} configured.')


provision()
if data.get('test'):
    from hermes_cli.mcp_config import _probe_single_server, _resolve_mcp_server_config
    from tools.toolsets import _get_platform_tools
    import accounts
    before = config.read_user_config_raw()
    provision()
    assert config.read_user_config_raw() == before
    servers = before['mcp_servers']
    assert set(accounts.NATIVE) | set(accounts.GOOGLE) | {'affine', 'github', 'shopify', 'spotify'} == set(servers)
    for name, key in (('github', 'github'), ('affine', 'affine_token')):
        assert data[key] not in config.get_config_path().read_text()
        assert _resolve_mcp_server_config(servers[name])['headers']['Authorization'] == 'Bearer ' + data[key]
    assert 'railway' not in _get_platform_tools(before, 'telegram')
    tools = _probe_single_server('spotify', dict(servers['spotify'], enabled=True))
    assert 'playlists' in {name for name, _ in tools}
    print('PASS: repeat install, MCP catalog, OAuth defaults, credential isolation and Spotify stdio.')
