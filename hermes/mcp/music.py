"""Spotify personal Web API tools over MCP stdio."""
from typing import Literal
import re

from mcp.server.mcpserver import MCPServer
from accounts import access_token, http

server = MCPServer('Spotify', log_level='WARNING')


def request(path, method='GET', *, payload=None, **params):
    token = access_token('spotify')
    reply = http.request(method, 'https://api.spotify.com/v1/' + path, timeout=20,
                         headers={'Authorization': 'Bearer ' + token}, json=payload,
                         params={k: v for k, v in params.items() if v is not None})
    if not reply.is_success:
        raise ValueError(f'Spotify returned {reply.status_code}: {reply.text[:250]}')
    return reply.json() if reply.content else {'status': 'no active playback' if method == 'GET' else 'ok'}


def brief(item):
    if not item:
        return None
    return {'name': item.get('name'), 'uri': item.get('uri'), 'id': item.get('id'),
            'artists': [x['name'] for x in item.get('artists', [])],
            'url': item.get('external_urls', {}).get('spotify')}


def playlist_id(value):
    if not re.fullmatch('[A-Za-z0-9]{22}', value):
        raise ValueError('Provide a Spotify playlist ID.')
    return value


@server.tool()
def search(query: str, kind: Literal['track', 'artist', 'album', 'playlist', 'episode'] = 'track',
           limit: int = 8):
    """Search Spotify for music, playlists or podcast episodes and their URIs."""
    result = request('search', q=query, type=kind, limit=min(max(1, limit), 10))
    return [brief(item) for item in result[kind + 's']['items'] if item]


@server.tool()
def playlists(offset: int = 0):
    """List up to 30 of the current user's playlists."""
    return [brief(x) for x in request('me/playlists', limit=30, offset=offset)['items']]


@server.tool()
def songs(playlist: str | None = None, offset: int = 0):
    """List tracks in a playlist by ID, or liked tracks when no ID is passed."""
    path = 'playlists/' + playlist_id(playlist) + '/items' if playlist else 'me/tracks'
    return [brief(x.get('item') or x.get('track')) for x in request(path, limit=30, offset=offset)['items'] if x]


@server.tool()
def now_playing():
    """Get playback status, current track and active Spotify Connect device."""
    data = request('me/player')
    return {'is_playing': data.get('is_playing', False), 'track': brief(data.get('item')),
            'progress_ms': data.get('progress_ms'), 'device': data.get('device')}


@server.tool()
def devices():
    """List available Spotify Connect devices and IDs."""
    return request('me/player/devices')


@server.tool()
def playback(action: Literal['play', 'pause', 'next', 'previous'], uri: str | None = None,
             device_id: str | None = None):
    """Control a device. For play, optionally supply a Spotify track, album, artist or playlist URI."""
    body = None
    if uri:
        if action != 'play' or not re.fullmatch(r'spotify:(track|album|artist|playlist):[A-Za-z0-9]{22}', uri):
            raise ValueError('A valid URI is only accepted with play.')
        body = {'uris': [uri]} if uri.startswith('spotify:track:') else {'context_uri': uri}
    return request('me/player/' + action, 'POST' if action in ('next', 'previous') else 'PUT',
                   device_id=device_id, payload=body)


@server.tool()
def queue_track(track_uri: str, device_id: str | None = None):
    """Add one track to the playback queue."""
    if not re.fullmatch('spotify:track:[A-Za-z0-9]{22}', track_uri):
        raise ValueError('Use a Spotify track URI.')
    return request('me/player/queue', 'POST', uri=track_uri, device_id=device_id)


@server.tool()
def create_private_playlist(name: str, description: str = ''):
    """Create a private playlist and return its ID."""
    return brief(request('me/playlists', 'POST', payload={'name': name, 'description': description, 'public': False}))


@server.tool()
def add_tracks(playlist: str, track_uris: list[str]):
    """Append 1–100 tracks to a private playlist by ID."""
    if not 1 <= len(track_uris) <= 100 or any(not re.fullmatch('spotify:track:[A-Za-z0-9]{22}', uri) for uri in track_uris):
        raise ValueError('Use 1–100 Spotify track URIs.')
    return request('playlists/' + playlist_id(playlist) + '/items', 'POST', payload={'uris': track_uris})


if __name__ == '__main__':
    server.run(transport='stdio')
