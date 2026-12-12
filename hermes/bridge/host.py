"""Run as the host user. Only this side selects projects, permissions and OpenCode routes."""
import base64
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path.home() / '.local/share/hermes-opencode'
CONFIG = ROOT / 'settings.json'
SESSIONS = ROOT / 'sessions.json'
CLIENT = '/opt/data/opencode-bridge/client.py'
PERMISSIONS = [
    {'action': '*', 'resource': '*', 'effect': 'deny'},
    {'action': 'read', 'resource': '*', 'effect': 'allow'},
    *({'action': 'read', 'resource': path, 'effect': 'deny'}
      for path in ('/*', '../*', '*/../*', '*.env*', '*.pem', '*.key', '.git/*', '*/.git/*')),
]


def save(path, obj):
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False) as tmp:
        json.dump(obj, tmp, indent=2)
    os.replace(tmp.name, path)


def api(config, method, route, data=None, timeout=12):
    args = [config['opencode'], 'api', method, '/api/' + route]
    if data is not None:
        args += ['--data', json.dumps(data)]
    result = subprocess.run(args, timeout=timeout, capture_output=True, cwd=Path.home())
    if result.returncode:
        raise RuntimeError('OpenCode request failed')
    return json.loads(result.stdout)['data'] if result.stdout.strip() else None


def link(config, sid):
    url = config['web']
    key = base64.urlsafe_b64encode(url.encode()).decode().rstrip('=')
    return f'{url}/server/{key}/session/{sid}'


def handle(request):
    config = json.loads(CONFIG.read_text())
    projects = config['projects']
    sessions = json.loads(SESSIONS.read_text()) if SESSIONS.exists() else {}
    action, args = request['action'], request['args']
    if action == 'list':
        active = api(config, 'get', 'session/active')
        return {'projects': sorted(projects), 'access': 'read-only planning',
                'recent': [dict(session=sid, project=record['project'], title=record['title'],
                                running=sid in active, url=link(config, sid))
                           for sid, record in reversed(sessions.items()) if record['project'] in projects][:10]}
    if action not in ('start', 'followup', 'status', 'stop'):
        raise ValueError('Unknown action')
    prompt = args.get('prompt')
    if action in ('start', 'followup'):
        if not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= 8000:
            raise ValueError('Supply a task of 1 to 8000 characters')
    if action == 'start':
        project = args.get('project')
        if project not in projects:
            raise ValueError('Project not enabled. Use list to see available projects.')
        directory = projects[project]
        root = Path(directory)
        if not root.is_dir() or str(root.resolve()) != directory:
            raise ValueError('Project moved or unavailable')
        title = args.get('title') or 'Planning'
        if not isinstance(title, str):
            raise ValueError('Expected a title')
        title = 'Hermes · ' + project + ' · ' + ' '.join(title.split())[:72]
        info = api(config, 'post', 'session', {
            'title': title, 'agent': 'plan', 'permissions': PERMISSIONS,
            'location': {'directory': directory}, 'metadata': {'source': 'hermes-telegram'}})
        sid = info['id']
        if not re.fullmatch(r'ses_[a-zA-Z0-9_-]+', sid):
            raise ValueError('Unexpected session ID')
        sessions[sid] = dict(project=project, title=title, directory=directory)
        save(SESSIONS, sessions)
    else:
        sid = args.get('session')
        if not isinstance(sid, str) or sid not in sessions:
            raise ValueError('Use a session created through this bridge')
        info = api(config, 'get', f'session/{sid}')
    record = sessions[sid]
    directory = record['directory']
    if (projects.get(record['project']) != directory or str(Path(directory).resolve()) != directory
            or info['location']['directory'] != directory or info.get('agent') != 'plan'
            or info.get('permissions') != PERMISSIONS or info.get('time', {}).get('archived')):
        raise ValueError('Project, session, or permissions have changed. Open it in OpenCode.')
    route = f'session/{sid}'
    result = dict(session=sid, project=record['project'], title=record['title'], url=link(config, sid))
    if action in ('start', 'followup'):
        queued = api(config, 'post', route + '/prompt', {
            'text': prompt, 'delivery': 'steer', 'resume': args.get('draft') is not True})
        return dict(result, state='draft' if args.get('draft') is True else 'submitted',
                    message=queued['id'])
    if action == 'stop':
        api(config, 'post', route + '/interrupt')
    if args.get('wait') is True and action == 'status':
        try:
            api(config, 'post', 'experimental/' + route + '/wait', timeout=15)
        except subprocess.TimeoutExpired:
            pass
    if sid in api(config, 'get', 'session/active'):
        needs_input = api(config, 'get', route + '/permission') or api(config, 'get', route + '/form')
        return dict(result, state='open Web for input' if needs_input else 'running')
    if api(config, 'get', route + '/inbox'):
        return dict(result, state='pending in inbox')
    info = api(config, 'get', route)
    result['state'] = info.get('outcome', 'idle')
    if result['state'] == 'succeeded':
        messages = api(config, 'get', route + '/message?type=assistant&limit=1&order=desc')
        if messages:
            result['reply'] = '\n'.join(part['text'] for part in messages[0]['content']
                                        if part['type'] == 'text')[:6000]
    return result


def serve():
    config = json.loads(CONFIG.read_text())
    cmd = [config['docker'], '--context', 'rootless', 'exec', '-i', '-u', 'hermes',
           '-w', '/opt/hermes', 'hermes', '/opt/hermes/.venv/bin/python', CLIENT, 'relay']
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as relay:
        while line := relay.stdout.readline(65537):
            if len(line) > 65536:
                relay.terminate()
                raise RuntimeError('Oversized message')
            try:
                request = json.loads(line)
                response = handle(request)
            except ValueError as exc:
                response = {'error': str(exc) if type(exc) is ValueError else 'Invalid request or response'}
            except Exception as exc:
                print('Bridge error:', type(exc).__name__, file=sys.stderr, flush=True)
                response = {'error': 'Check OpenCode Web and list recent tasks before retrying.'}
            relay.stdin.write(json.dumps(response).encode() + b'\n')
            relay.stdin.flush()


if __name__ == '__main__':
    os.umask(0o077)
    serve()
