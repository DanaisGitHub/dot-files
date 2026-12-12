# Hermes on a VPS

This is an optional installation for one owner. Run commands from the repository
root on the VPS as the normal login user. The general dotfiles installer never
starts containers or signs in to accounts.

| Component | What it does |
|---|---|
| [Gateway](compose.yaml) | Pinned Hermes image, ChatGPT subscription via Codex OAuth, persistent `hermes-data` volume, restart on boot, no published ports. |
| [Telegram manager](telegram/README.md) | Owner verification, five topics, and optional separate assistant profiles. |
| [MCP helper](mcp/mcp-connect) | Sign in on a remote machine, verify access, and share the connection with OpenCode on that machine. |
| [OpenCode bridge](bridge/install.py) | Read-only planning sessions in explicitly selected projects, with links back to OpenCode Web. |
| [Phone pairing](phone/opencode-phone) | Private HTTPS via Tailscale Serve and a short-lived OpenCode pairing QR code. |

## Fresh installation

1. Install Git, Python 3.10+, [rootless Docker and Compose](https://docs.docker.com/engine/security/rootless/).
   The login user needs subordinate UIDs/GIDs and a working user systemd session.
   If Docker's rootless extras are installed but not initialized, run
   `dockerd-rootless-setuptool.sh install` as that user. Use the `rootless`
   context throughout. Install [OpenCode V2](../OPENCODE-V2.md) on the host for
   shared MCPs and the planning bridge.

   ```bash
   sudo loginctl enable-linger "$USER"
   systemctl --user enable --now docker.service
   docker --context rootless info
   docker --context rootless compose version
   ```

2. Run the installer. For just the gateway, use `python3 hermes/install.py`.
   To recreate the full install, first run `gh auth login` for GitHub, then:

   ```bash
   python3 hermes/install.py --github --nextcloud --affine
   ```

   Each flag is optional. Enter the **MCP** endpoints (including their paths)
   and the AFFiNE bearer token in the hidden prompts. Nextcloud needs an
   OAuth-enabled MCP endpoint; the login helper expects its authorization
   page on the same host. A different authorization host can be pinned in
   `~/.local/share/personal-mcp/nextcloud-host` (hostname and optional port only).
   The GitHub proxy adds the host's `gh` credential to requests to the official
   GitHub MCP endpoint. Hermes receives a separate relay key.

3. After the gateway starts, authorize your own ChatGPT subscription. The
   [initial configuration](config.example.yaml) selects `openai-codex` with
   `gpt-6.2-sol` and medium reasoning. Use `hermes model` inside the container
   to pick a different available model if needed.

   ```bash
   docker --context rootless exec -it -u hermes hermes hermes auth add openai-codex --type oauth --no-browser
   docker --context rootless restart hermes
   docker --context rootless exec -u hermes hermes hermes chat -Q -q 'Reply with only: Hermes is online.'
   ```

4. For Telegram, create a dedicated manager with [BotFather](https://t.me/BotFather).
   Run `./hermes/telegram/setup` and follow the [owner pairing steps](telegram/README.md#first-run-on-an-already-prepared-vps).
   Start the new bot and wait for **Personal**, **Development**, **Notion**,
   **Research** and **Projects** to appear. The manager writes the owner's
   verified ID and chat restrictions before saving the bot credential.

## Connect accounts

In an existing VPS terminal, run:

```bash
~/.local/bin/mcp-connect terminal
```

Enter a service name. Open the link in a browser and approve the desired
account. When redirected to `127.0.0.1`, copy the entire address (even if the
page fails to load) into the **hidden terminal prompt**. The helper checks
the state and exchanges the code with PKCE. Never put the redirect in chat.
Use `+name` from the menu to request authorization again. For Railway you
can also run `~/.local/bin/mcp-connect railway` directly.

For a browser-based menu with automatic callbacks, run the following on the
**computer running the browser**, replacing `myvps-dev` with your SSH alias:

```bash
ssh -t -o ExitOnForwardFailure=yes -L 127.0.0.1:27890:127.0.0.1:27890 myvps-dev .local/bin/mcp-connect
```

Open the printed private link in that browser, connect one account at a
time, then press Ctrl+C in the SSH terminal. Running the tunnel from inside
the VPS creates a port conflict; use terminal mode there.

| Service | Setup |
|---|---|
| `affine`, `github` | After installing with the corresponding flags, run `~/.local/bin/mcp-connect check affine` and `~/.local/bin/mcp-connect check github`. |
| `notion`, `nextcloud`, `cloudflare-api`, `railway` | Approve the workspace or account. Cloudflare requests read access to account, zone and DNS data. Railway requests member access to the workspaces you select. |
| `google` | Use [Google personal mode](https://console.cloud.google.com/auth/overview/personal?apis=ws,wsmcp,tasksmcp&clientType=desktop&isAgent=true), Desktop app, **Use this client for an AI-powered agent**. One login covers Gmail, Calendar and Drive. Each must pass a read check. |
| `spotify` | Create a [Spotify Personal Web API app](https://developer.spotify.com/dashboard) using Premium. Register `http://127.0.0.1:27890/callback` exactly. The nine [local tools](mcp/music.py) need the client ID only. Playback uses an existing Spotify Connect device. |
| `shopify` | Hermes enables documentation search only. The global OpenCode entry is separate. |
| [Optional catalog](mcp/catalog.py) | Tailscale Docs, Sentry, Granola, PostHog, Stripe, Slack, Figma, Airtable, Atlassian Rovo, Canva, ClickUp, Consensus, Datadog, Dropbox, Higgsfield, Linear, monday.com, Supabase, Vercel and Zoom. Availability, client registration and scopes depend on each provider. |

The installer stages OAuth services disabled. A successful check enables the
Hermes entry and writes a local stdio command to `~/.opencode/opencode.json`,
which overrides the same-name global entry for projects under your home
directory. That command uses `docker exec` to reuse the Hermes login. It
contains no tokens. Other projects can still use the global OpenCode MCPs
and `/mcps` sign-in. A catalog-only check establishes tool discovery, not
permission to read the account.

```bash
~/.local/bin/mcp-connect check railway
docker --context rootless exec -u hermes hermes hermes mcp list
opencode mcp list
```

## Personal WhatsApp

The [WhatsApp MCP](whatsapp/server.py) shares one linked device between Hermes
and OpenCode. It uses [wacli](https://github.com/openclaw/wacli), an unofficial
WhatsApp Web client. Incoming messages are searchable data. They do not trigger
agent runs or automatic replies.

With the gateway running, install once from the repository root on Linux
(amd64 or arm64). The installer verifies the pinned release checksum and
adds both MCP entries. Use a private VPS terminal for linking:

```bash
python3 hermes/whatsapp/setup.py
~/.local/bin/whatsapp-link
```

On the phone, open **WhatsApp → Linked devices → Link a device** and scan
the terminal QR code. For a phone-only session, run `whatsapp-link --phone`
instead and choose **Link with phone number instead**. Enter the displayed
code in WhatsApp. Leave the terminal open until initial sync finishes.

`whatsapp-link --status` checks the phone link and live sync separately from
MCP discovery. Try “Summarize my unread WhatsApp chats” or “Search WhatsApp
for the meeting address.” Available history depends on what the phone syncs.
Text sending is off by default. Run `whatsapp-link --send` to enable it for
both assistants, or `whatsapp-link --read-only` to turn it off again.

The [sync service](whatsapp/compose.yaml) starts after linking, publishes no
ports and mounts only `personal-mcp/whatsapp` from `hermes-data`. Its private
store includes device credentials and synced messages. Unlinking the device
in WhatsApp revokes access but does not erase the local archive.

## OpenCode from your phone

Optional. Install Tailscale on both devices and sign in to the same tailnet.
The pairing helper needs `curl`, `jq`, OpenCode on `PATH`, and permission to
run Tailscale Serve. It checks for a password-protected loopback service and
private HTTPS without Funnel. If your OpenCode binary is elsewhere, update
the installed unit's `PATH` before enabling it.

```bash
mkdir -p ~/.config/systemd/user
cp -n hermes/phone/opencode-start.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now opencode-start.service
~/.local/bin/opencode-phone
```

Once the Telegram Development topic exists, enable the host relay. Supply
the HTTPS origin printed by the phone helper and one `--project NAME=PATH`
per project. Omit `--web` for loopback-only links.

```bash
python3 hermes/bridge/install.py --project "dotfiles=$PWD" --web https://your-host.your-tailnet.ts.net
systemctl --user status hermes-opencode.service
docker --context rootless exec -u hermes hermes hermes mcp test opencode
```

The host keeps the project list and session IDs. The container gets a private
socket relay, not the Docker socket or OpenCode password. Ask in Development:
“Use OpenCode to review the dotfiles project and send me the plan.” The
relay supports listing, starting, following up, checking and stopping plans.
Open the returned Web link to review the result.

## Rebuilds and checks

The installer seeds settings on a new volume and adds missing MCP definitions
on subsequent runs. It refuses to replace an independently managed gateway
or proxy. Re-run with the same flags from the same checkout for updates.
Reinstall the bridge separately after changing it. Use `docker --context rootless compose -f hermes/compose.yaml ps`
for the main stack and `docker --context rootless compose -f hermes/telegram/compose.yaml ps`
for the manager.

These tests use disposable filesystems and no network inside the test
containers. Docker may download the pinned images first.

```bash
python3 hermes/install.py --test
./hermes/telegram/test
```

Git restores the software and configuration, not your accounts. Keep
`hermes-data`, `hermes-telegram-control`, `~/.local/share/personal-mcp`,
`~/.local/share/hermes-opencode` and OpenCode's local state private. They
can contain refresh tokens, bot credentials, projects, conversations and
pairing data. Back them up separately with encryption if you need continuity.
On a fresh installation, pair Telegram and sign in again.
