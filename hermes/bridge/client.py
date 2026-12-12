"""Hermes stdio MCP and private socket relay. No OpenCode password or Docker socket."""
import asyncio
import fcntl
import json
import os
from pathlib import Path
import select
import socket
import sys

ROOT = Path('/opt/data/opencode-bridge')
SOCKET = str(ROOT / 'requests.sock')
LIMIT = 65536


def relay():
    os.umask(0o177)
    with (ROOT / 'relay.lock').open('a') as lock, socket.socket(socket.AF_UNIX) as listener:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        Path(SOCKET).unlink(missing_ok=True)
        listener.bind(SOCKET)
        listener.listen(8)
        while True:
            ready, _, _ = select.select([listener, sys.stdin], [], [])
            if sys.stdin in ready:
                return
            conn, _ = listener.accept()
            with conn:
                conn.settimeout(5)
                try:
                    line = conn.makefile('rb').readline(LIMIT + 1)
                    if len(line) > LIMIT or not line.endswith(b'\n'):
                        continue
                    sys.stdout.buffer.write(line)
                    sys.stdout.buffer.flush()
                    result = sys.stdin.buffer.readline()
                    if not result:
                        return
                    conn.sendall(result)
                except (socket.timeout, BrokenPipeError, ConnectionResetError):
                    continue


def request(action, args):
    data = json.dumps(dict(action=action, args=args), ensure_ascii=False).encode() + b'\n'
    if len(data) > LIMIT:
        return {'error': 'Request too long'}
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(50)
        client.connect(SOCKET)
        client.sendall(data)
        return json.loads(client.makefile('rb').readline())


async def mcp():
    from mcp import stdio_server, types
    from mcp.server import Server
    session = {'type': 'string', 'description': 'Session ID returned by start or list.'}
    prompt = {'type': 'string', 'minLength': 1, 'maxLength': 8000}
    draft = {'type': 'boolean', 'description': 'True queues the message without running the model.'}

    def tool(name, description, required=(), **properties):
        return types.Tool(name=name, description=description, inputSchema={
            'type': 'object', 'properties': properties, 'required': list(required), 'additionalProperties': False})

    tools = [
        tool('list', 'List enabled VPS project names and recent Hermes-created OpenCode sessions.'),
        tool('start', 'Start a read-only OpenCode plan in an enabled project. Returns a Web link. '
             'Use status to get the reply.', ['project', 'prompt'], project={'type': 'string'},
             title={'type': 'string', 'maxLength': 72}, prompt=prompt, draft=draft),
        tool('followup', 'Send a follow-up to the same OpenCode plan.', ['session', 'prompt'],
             session=session, prompt=prompt, draft=draft),
        tool('status', 'Check a task and return its final answer. Set wait=true to wait up to 15 seconds.',
             ['session'], session=session, wait={'type': 'boolean'}),
        tool('stop', 'Interrupt a running OpenCode task on explicit request.', ['session'], session=session),
    ]

    async def listing(ctx, params):
        return types.ListToolsResult(tools=tools)

    async def call(ctx, params):
        try:
            result = await asyncio.to_thread(request, params.name, params.arguments or {})
        except (OSError, ValueError):
            result = {'error': 'Bridge unavailable. Check OpenCode Web before repeating a task.'}
        return types.CallToolResult(isError='error' in result,
                                    content=[types.TextContent(type='text', text=json.dumps(result))])

    server = Server('opencode', version='1', on_list_tools=listing, on_call_tool=call)
    async with stdio_server() as streams:
        await server.run(*streams, server.create_initialization_options())


if __name__ == '__main__':
    if sys.argv[1:] == ['relay']:
        relay()
    else:
        asyncio.run(mcp())
