"""Shared, private MCP transports and sign-in worker for the Hermes container."""
import asyncio
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sys
import tempfile
import time
from urllib.parse import parse_qs, urlencode, urlsplit

import anyio
import httpx2 as http
from mcp import ClientSession, stdio_server
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client
from catalog import SERVICES

ROOT = Path('/opt/data/personal-mcp')
os.environ.setdefault('HERMES_HOME', str(ROOT.parent))
REDIRECT = 'http://127.0.0.1:27890/callback'
NATIVE = ('notion', 'nextcloud', 'cloudflare-api', 'railway', *SERVICES)
GOOGLE = {
    'gmail': 'https://gmailmcp.googleapis.com/mcp/v1',
    'google-calendar': 'https://calendarmcp.googleapis.com/mcp/v1',
    'google-drive': 'https://drivemcp.googleapis.com/mcp/v1',
}
PROVIDERS = {
    'google': ('https://accounts.google.com/o/oauth2/v2/auth', 'https://oauth2.googleapis.com/token',
               ' '.join('https://www.googleapis.com/auth/' + scope for scope in (
                   'gmail.readonly', 'gmail.compose', 'calendar.calendarlist.readonly',
                   'calendar.events', 'drive.readonly', 'drive.file'))),
    'spotify': ('https://accounts.spotify.com/authorize', 'https://accounts.spotify.com/api/token',
                'user-read-playback-state user-modify-playback-state user-library-read '
                'playlist-read-private playlist-read-collaborative playlist-modify-private'),
}
os.umask(0o077)


def send(**data):
    print(json.dumps(data), flush=True)


def persist(provider, credentials, response):
    response.raise_for_status()
    token = response.json()
    record = {**credentials, 'access_token': token['access_token'],
              'refresh_token': token.get('refresh_token') or credentials.get('refresh_token'),
              'expiry': time.time() + int(token['expires_in'])}
    if not record['refresh_token']:
        raise RuntimeError('Missing refresh token')
    with tempfile.NamedTemporaryFile('w', dir=ROOT, delete=False) as tmp:
        json.dump(record, tmp)
    os.replace(tmp.name, ROOT / (provider + '.json'))
    return record


def access_token(provider):
    with (ROOT / (provider + '.lock')).open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        record = json.loads((ROOT / (provider + '.json')).read_text())
        if time.time() >= record['expiry'] - 100:
            fields = {k: record[k] for k in ('client_id', 'client_secret', 'refresh_token') if k in record}
            response = http.post(PROVIDERS[provider][1], timeout=15,
                                 data={**fields, 'grant_type': 'refresh_token'})
            record = persist(provider, record, response)
        return record['access_token']


class GoogleAuth(http.Auth):
    async def async_auth_flow(self, request):
        if str(request.url) not in GOOGLE.values():
            raise ValueError('Unrecognized Workspace resource')
        request.headers['Authorization'] = 'Bearer ' + await asyncio.to_thread(access_token, 'google')
        yield request


def transport(name):
    if name in GOOGLE:
        return GOOGLE[name], create_mcp_http_client(auth=GoogleAuth())
    if name not in (*NATIVE, 'github', 'affine'):
        raise ValueError('Unknown resource')
    from hermes_cli.mcp_config import _get_mcp_servers, _resolve_mcp_server_config
    from tools.mcp.auth.coordinator import get_manager
    config = _resolve_mcp_server_config(_get_mcp_servers()[name])
    url = config['url']
    if name in SERVICES and url != SERVICES[name][1]:
        raise ValueError('Unexpected resource URL')
    auth = get_manager().get_or_build_provider(name, url, config.get('oauth')) if name in NATIVE else None
    return url, create_mcp_http_client(headers=config.get('headers'), auth=auth)


async def bridge(name):
    """Forward MCP messages in both directions, including interactive approval requests."""
    url, client = transport(name)
    async with client, streamable_http_client(url, http_client=client, max_sse_event_size=32 * 1024**2) as upstream:
        async with stdio_server() as local, local[1], anyio.create_task_group() as group:
            async def pump(reader, writer):
                async for msg in reader:
                    if isinstance(msg, Exception):
                        raise msg
                    await writer.send(msg)
                group.cancel_scope.cancel()
            group.start_soon(pump, local[0], upstream[1])
            group.start_soon(pump, upstream[0], local[1])


async def verify(name):
    if name in SERVICES:
        from hermes_cli.mcp_config import _oauth_tokens_present
        if not _oauth_tokens_present(name):
            raise PermissionError('Sign in first')
    if name == 'spotify':
        response = await asyncio.to_thread(http.get, 'https://api.spotify.com/v1/me/playlists?limit=1',
                                            headers={'Authorization': 'Bearer ' + access_token(name)}, timeout=15)
        response.raise_for_status()
        return 'playlists'
    url, client = transport(name)
    async with client, streamable_http_client(url, http_client=client, max_sse_event_size=32 * 1024**2) as streams, ClientSession(*streams) as session:
        await session.initialize()
        tools = {tool.name: tool for tool in (await session.list_tools()).tools}
        if not tools:
            raise RuntimeError('Empty catalog')
        choices = {
            'affine': [('doc_search', {'query': 'hermes-mcp-test-14260a', 'limit': 1})],
            'github': [('get_me', {})],
            'railway': [('whoami', {})],
            'gmail': [('list_labels', {})],
            'google-calendar': [('list_calendars', {'pageSize': 1})],
            'google-drive': [('search_files', {'pageSize': 1, 'excludeContentSnippets': True})],
            'notion': [('notion-get-users', {'user_id': 'self'}), ('notion-get-teams', {})],
            'cloudflare-api': [('accounts_list', {}), ('execute', {
                'code': "async () => { const r = await cloudflare.request({method:'GET',path:'/accounts'}); return r.success; }"})],
            'nextcloud': [(n, {}) for n in ('get_current_user', 'nc_get_current_user', 'nc_user_get_current',
                                          'nc_calendar_list_calendars', 'list_calendars', 'nc_notes_list_notes')],
        }
        for tool, args in choices.get(name, ()):
            if tool not in tools:
                continue
            result = await session.call_tool(tool, args)
            if not result.is_error:
                return tool
        if name in GOOGLE or name in ('github', 'affine', 'railway'):
            raise RuntimeError('Read check failed')
        return f'authorized catalog: {len(tools)} tools; account read unverified'


def authorize_personal(name, form):
    client_id = form.get('client_id', '').strip()
    valid_id = r'[\w.-]+\.apps\.googleusercontent\.com' if name == 'google' else r'[a-zA-Z0-9]{32}'
    if not re.fullmatch(valid_id, client_id):
        raise ValueError('Client ID format')
    credentials = {'client_id': client_id}
    extras = {}
    if name == 'google':
        credentials['client_secret'] = form['client_secret'].strip()
        if not credentials['client_secret']:
            raise ValueError('Client secret required')
        extras = {'access_type': 'offline', 'prompt': 'consent'}
    auth, token, scope = PROVIDERS[name]
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    send(url=auth + '?' + urlencode({'client_id': client_id, 'response_type': 'code', 'redirect_uri': REDIRECT,
                                     'scope': scope, 'state': state, 'code_challenge_method': 'S256',
                                     'code_challenge': challenge, **extras}))
    reply = json.loads(input())
    if not secrets.compare_digest(reply['state'], state) or not reply.get('code'):
        raise ValueError('Invalid callback')
    response = http.post(token, timeout=20, data={**credentials, 'grant_type': 'authorization_code',
                         'code': reply['code'], 'code_verifier': verifier, 'redirect_uri': REDIRECT})
    persist(name, credentials, response)


async def authorize_native(name):
    from hermes_cli.mcp_config import _get_mcp_servers, _probe_single_server, _oauth_tokens_present
    from tools.mcp.auth.coordinator import interactive_login
    from tools.mcp.auth.flows import DashboardOAuthFlow, dashboard_oauth_flow
    config = dict(_get_mcp_servers()[name], enabled=True)
    if name in SERVICES and config.get('url') != SERVICES[name][1]:
        raise ValueError('Unexpected OAuth resource')
    flow = DashboardOAuthFlow(secrets.token_urlsafe(), name, '/opt/data', REDIRECT)

    def login():
        try:
            with dashboard_oauth_flow(flow), interactive_login():
                _probe_single_server(name, config, connect_timeout=340)
        except Exception as exc:
            flow.mark_error(type(exc).__name__)
            raise
        finally:
            flow.mark_worker_done()

    job = asyncio.create_task(asyncio.to_thread(login))
    try:
        url = await flow.wait_for_authorization_url(35)
        if parse_qs(urlsplit(url).query).get('redirect_uri') != [REDIRECT]:
            raise ValueError('Wrong callback port')
        send(url=url)
        reply = json.loads(await asyncio.to_thread(input))
        flow.deliver_callback(code=reply.get('code'), state=reply.get('state'),
                              error=reply.get('error'), iss=reply.get('iss'))
    finally:
        if not flow._callback_ready.is_set():
            flow.mark_error('Cancelled', cancelled=True)
        await job
    if not _oauth_tokens_present(name):
        raise RuntimeError('No token saved')
    # The probe ran on Hermes' worker loop. Reopen its persisted grant on the verification loop.
    from tools.mcp.auth.coordinator import get_manager
    get_manager().evict(name)


def enable(names):
    from hermes_cli.mcp_config import _get_mcp_servers, save_mcp_server_enabled
    servers = _get_mcp_servers()
    for name in names:
        if servers[name].get('enabled') is False:
            save_mcp_server_enabled(name, True)


async def main(mode, name):
    if mode == 'serve':
        await bridge(name)
        return
    if mode == 'login':
        form = json.loads(input())
        if name in NATIVE:
            await authorize_native(name)
        else:
            authorize_personal(name, form)
    elif mode != 'check':
        raise ValueError('Unknown operation')
    verified = {}
    failed = {}
    for item in (GOOGLE if name == 'google' else [name]):
        try:
            verified[item] = await asyncio.wait_for(verify(item), 30)
        except Exception as exc:
            failed[item] = reason(exc)
    if verified:
        enable(verified)
    send(verified=verified, failed=failed)


def reason(exc):
    while isinstance(exc, BaseExceptionGroup):
        exc = exc.exceptions[0]
    status = getattr(getattr(exc, 'response', None), 'status_code', None)
    return type(exc).__name__ + (f' (HTTP {status})' if status else '')


if __name__ == '__main__':
    try:
        asyncio.run(main(*sys.argv[1:]))
    except Exception as exc:
        if sys.argv[1] == 'serve':
            print('MCP transport stopped:', reason(exc), file=sys.stderr)
        else:
            send(error=reason(exc))
        sys.exit(1)
