"""Optional remote MCPs. Importing this module never contacts a provider."""
import json
from urllib.parse import urlsplit

# Server ID -> (label, resource URL, expected OAuth authorization host).
SERVICES = {
    'sentry': ('Sentry', 'https://mcp.sentry.dev/mcp', 'mcp.sentry.dev'),
    'granola': ('Granola', 'https://mcp.granola.ai/mcp', 'mcp-auth.granola.ai'),
    'posthog': ('PostHog', 'https://mcp.posthog.com/mcp', 'oauth.posthog.com'),
    'stripe': ('Stripe', 'https://mcp.stripe.com', 'access.stripe.com'),
    'slack': ('Slack', 'https://mcp.slack.com/mcp', 'slack.com'),
    'figma': ('Figma', 'https://mcp.figma.com/mcp', 'www.figma.com'),
    'tailscale-docs': ('Tailscale Docs', 'https://tailscale.mcp.kapa.ai/', 'mcp.kapa.ai'),
    'airtable': ('Airtable', 'https://mcp.airtable.com/mcp', 'airtable.com'),
    'atlassian-rovo': ('Atlassian Rovo', 'https://mcp.atlassian.com/v1/mcp/authv2', 'auth.atlassian.com'),
    'canva': ('Canva', 'https://mcp.canva.com/mcp', 'mcp.canva.com'),
    'clickup': ('ClickUp', 'https://mcp.clickup.com/mcp', 'mcp.clickup.com'),
    'consensus': ('Consensus', 'https://mcp.consensus.app/mcp', 'consensus.app'),
    'datadog': ('Datadog', 'https://mcp.datadoghq.com/v1/mcp', 'app.datadoghq.com'),
    'dropbox': ('Dropbox', 'https://mcp.dropbox.com/mcp', 'www.dropbox.com'),
    'higgsfield': ('Higgsfield', 'https://mcp.higgsfield.ai/mcp', 'higgsfield.ai'),
    'linear': ('Linear', 'https://mcp.linear.app/mcp', 'mcp.linear.app'),
    'monday-com': ('monday.com', 'https://mcp.monday.com/mcp', 'auth.monday.com'),
    'supabase': ('Supabase', 'https://mcp.supabase.com/mcp', 'api.supabase.com'),
    'vercel': ('Vercel', 'https://mcp.vercel.com', 'vercel.com'),
    'zoom': ('Zoom', 'https://mcp.zoom.us/mcp/meeting/streamable', 'zoom.us'),
}


def entry(name):
    oauth = {'redirect_port': 27890}
    if name in ('supabase', 'tailscale-docs', 'figma', 'slack'):
        oauth['token_endpoint_auth_method'] = 'client_secret_post'
    if name == 'zoom':
        oauth['token_endpoint_auth_method'] = 'client_secret_basic'
    if name == 'figma':
        oauth.update(client_name='Hermes Agent', scope='mcp:connect')
    if name in ('granola', 'stripe'):
        oauth['scope'] = 'mcp'
    if name == 'tailscale-docs':
        oauth['scope'] = 'openid'
    return {'url': SERVICES[name][1], 'auth': 'oauth', 'oauth': oauth, 'enabled': False}


def stage():
    from hermes_cli import config
    from hermes_cli.mcp_config import validate_mcp_server_entry
    from hermes_cli.plugins_state import _locked_plugin_state
    path = config.get_config_path()
    added = []
    with _locked_plugin_state(path), config._CONFIG_LOCK:
        raw = config.read_user_config_raw()
        servers = raw.setdefault('mcp_servers', {})
        for name in SERVICES:
            if name in servers:
                continue
            item = entry(name)
            if urlsplit(item['url']).scheme != 'https' or validate_mcp_server_entry(name, item):
                raise ValueError(f'Invalid MCP entry: {name}')
            servers[name] = item
            added.append(name)
        if added:
            config.atomic_config_replace(path, raw)
    print(json.dumps({'staged': added}))


if __name__ == '__main__':
    stage()
