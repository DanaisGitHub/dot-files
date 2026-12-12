# Hermes on Telegram

**One owner, one VPS, one token entered by hand.** Telegram is the phone app. Hermes and a small custom bot manager run on the VPS. OpenAI handles model requests through the owner's ChatGPT/Codex login. There is no need for an incoming web port, Telegram webhook, or hosted pairing service.

## Show the two chats first

| Where | What to demonstrate |
|---|---|
| **Manager** | `/bots` shows the assistants. `/new Scout research` offers a **Create Scout** button. The manager handles setup commands, not AI questions. |
| **Hermes** | Open **Personal**, **Development**, **Notion**, **Research**, or **Projects** and send a prompt. Each topic has a separate conversation; all five share the main assistant's profile, memory and tools. |
| **Scout** | This is a separate Telegram bot with its own Hermes profile, conversation history, memory files, instructions and Telegram tool settings. |

**Rule of thumb:** use a topic to change the subject, a bot to change the assistant. A topic called Notion or Development is a conversation label. It does not authorize Notion or connect OpenCode.

Each student should deploy their own copy with their own Telegram account, VPS and OpenAI login. The assistants on one installation use the same model account, server, and Hermes gateway. Profiles are not security boundaries for hosting unrelated people.

## First run on an already prepared VPS

1. **Phone:** open the verified [@BotFather](https://t.me/BotFather), send `/newbot`, and create a **dedicated manager**. Choose a unique username ending in `bot`. This is the only bot you create manually. Copy the API token. Stop screen sharing before showing the token or QR code.
2. **VPS:** run `./hermes/telegram/setup` from the repository root. Paste the token only at **Manager bot token (hidden)**. Nothing will appear as you type.
3. **Owner check:** the setup enables Bot Management Mode. If prompted, enable it yourself for the manager in the [BotFather Mini App](https://t.me/BotFather?startapp). Open the private link or scan the QR code and tap **Start**. Alternatively, send the eight digits displayed on the VPS to your manager in a private message. Check the displayed account and ID on the VPS, then type `y` and Enter. If the account is wrong, decline to get a new code. Temporary network interruptions retry automatically. If you need the same bot token again, use @BotFather → `/mybots` → your manager → **API Token**.
4. **Manager chat:** tap **Create Hermes**. Confirm in Telegram, **keeping the suggested username**. If the button disappears send `/retry`. If requested, open the new Hermes bot in BotFather → Bot Settings → Threads Settings. Enable Threaded Mode and allow users to create threads. Return to the manager and send `/retry`.
5. **Hermes chat:** tap **Open Hermes** in the manager, then **Start** in the new chat. This proves that your account can message the new bot before Hermes creates topics. Return to the manager and send `/bots`. When it shows `connected`, open **Personal** and send `Hello`. Each starter topic gets a short label message so Telegram displays it.
6. **More conversations:** send `/topic` to **Hermes** to turn on user-managed topic sessions. From **All Messages** start a new topic. Use `/topic help` for details. The main chat becomes a command area. Send regular prompts inside the topics.
7. **More assistants:** send `/new Scout research` to **the manager**, confirm creation without editing the suggested username, then tap **Open Scout → Start**. Check `/bots` and send Scout a message. No second token paste is needed.

## Phone reference

| Chat | Command | Result |
|---|---|---|
| Manager | `/start` | Begin main setup or resume a pending request |
| Manager | `/new Writer` | Chat and writing profile with memory and to-do tools |
| Manager | `/new Scout research` | Memory, to-do and web tools; web functionality depends on available providers |
| Manager | `/new Organizer planner` | Memory, to-do and scheduling tools |
| Manager | `/bots` | Bot links and the last gateway-reported connection state |
| Manager | `/retry` | Resume a pending request, for example after enabling threads |
| Manager | `/cancel` | Forget an unfinished request before installation. Does not delete a Telegram bot or profile. |
| Hermes | `/topic` | Turn on multi-session mode or check its status |
| Hermes, inside a topic | `/new` | Start a fresh session in that topic only |

Assistant names are 1–18 characters: start with a letter, then use letters, digits or underscores. One creation request is active at a time. The manager adds a random suffix for Telegram's unique username. The suggested username binds the request to the right new bot.

## Optional release notifications

After the **Development** topic exists, run these checks from the repository
root as the rootless Docker user. The script expects `/usr/bin/docker` and,
for the version comparison, the Bun installation at `~/.bun/bin/opencode`.

```bash
python3 -I hermes/telegram/voice-release-watch.py --check
python3 -I hermes/telegram/voice-release-watch.py --opencode-updates --check
```

`--check` verifies the destination without posting. To receive alerts, schedule
each command once a day without `--check`, using an absolute script path.
The first checks stable Hermes and OpenCode source for live voice using a
ChatGPT sign-in. The second compares the installed CLI to the latest stable
OpenCode release. The script records sent alerts in
`~/.local/state/voice-release-watch/`. It never installs updates.

## What runs where

```text
Phone → Telegram → manager container → Telegram's bot-management API
                         ↓ writes verified profile settings
Phone → Telegram → Hermes gateway → OpenAI (Codex login)
                         └→ authorized tools, e.g. Notion
```

- The official Hermes image runs both containers. The manager uses the custom Python code in `app/`; the main container runs the normal Hermes gateway. `compose.yaml` manages only the manager. Both use rootless Docker.
- The manager verifies a random one-time Start code and asks the operator to confirm the Telegram account. It accepts commands only from that account in a direct message, checks Telegram's creator ID and the requested username, requests owner-only access for each managed bot, and retrieves that bot's credential through the [Telegram Bot API](https://core.telegram.org/bots/features#managed-bots).
- Until you tap Start, only the manager reads that new bot's setup messages. Once verified, it writes the allowed user and notification destination **before** publishing the credential, then hands the bot over to Hermes. The gateway detects configuration changes and serves the profiles. Telegram clients may need to reopen a chat to show its topic list.
- `hermes-data` holds Hermes's model login, configuration, conversations and tool credentials. The main assistant uses the default profile. Additional assistants live in `profiles/tg-<numeric bot ID>/`. They receive the selected model and role settings, not a clone of your main profile's history or MCP configuration.
- `hermes-telegram-control` holds the manager's token, owner ID, pairing progress and bot list. The manager can write Hermes data but has no Docker socket. **Share the source archive only.** Do not distribute either volume, `.env`, `auth.json`, terminal captures or authorization links.

## Reproduce on a new Linux VPS

Prerequisites: [rootless Docker](https://docs.docker.com/engine/security/rootless/) with a `rootless` context and Docker Compose, available as the normal login user. For restart after logout/reboot, enable the user's Docker service and lingering for that user. The scripts assume a container named `hermes`, the named volume `hermes-data`, and the image version pinned in `compose.yaml`. These instructions are for a **fresh installation**, not a second copy over an existing one.

Use the [full gateway installer](../README.md#fresh-installation) for shared MCPs and OpenCode. For a standalone Telegram-only install instead, run from the checkout:

```bash
cd hermes/telegram
docker --context rootless info
docker --context rootless compose version
image=$(docker --context rootless compose config --images)
docker --context rootless volume create hermes-data
docker --context rootless run -d --name hermes --restart unless-stopped \
  -v hermes-data:/opt/data "$image" gateway run
```

After the gateway has started, authenticate with the student's own ChatGPT account. Select the OpenAI Codex provider and an available model in the model picker. If it offers the existing login, reuse it.

```bash
docker --context rootless exec -it hermes hermes auth add openai-codex --type oauth
docker --context rootless exec -it hermes hermes model
docker --context rootless restart hermes
docker --context rootless exec hermes hermes chat -Q -q 'Reply with only: Hermes is online.'
```

Verify the setup code without Telegram. `./test` runs inside a disposable, network-disabled container with fake Telegram messages, disposable storage and the real Hermes profile/configuration and authorization code. It does not use your live volumes.

```bash
./test
./setup
```

Continue with **First run** above. For a persistent setup terminal over SSH, use `tmux new-session -s hermes-setup -c "$PWD" ./setup` instead of `./setup`.

### Optional Notion connection (main profile)

With the full installer, run `~/.local/bin/mcp-connect terminal`, choose `notion`, and follow the [account instructions](../README.md#connect-accounts). Test with a read-only request in the Notion topic, such as "Find the page titled Project Roadmap and summarize its first section."

## Verify and troubleshoot

- No creation button: send `/start` or `/retry` in the **manager**, not Hermes. Check Bot Management Mode for the **manager**. Use a current Telegram app. If you edited the suggested username, use `/cancel` and start a fresh request; remove any unused bots yourself in BotFather.
- **Pending** in `/bots`: tap the new bot's **Start**, then send `/retry` to the manager. **Waiting for Hermes** means the gateway has not reported a connection yet. Check that the gateway is running. If its configuration watcher has not picked up the change, restart the `hermes` container when no task is running.
- Verify that a second Telegram account cannot get a response to `/bots` in the manager or use the assistants. Test two distinct topics and confirm each continues its own conversation. Long-term memory may still be available across topics.
- Restarting the VPS or the containers should preserve the manager and assistants. The manager is needed for provisioning, not ongoing chats with already connected bots. `docker --context rootless compose stop manager` pauses it; `docker --context rootless compose up -d manager` restores it. Do not delete volumes when restarting.

```bash
cd hermes/telegram
docker --context rootless compose ps
docker --context rootless compose logs --tail 20 manager
docker --context rootless exec hermes curl -fsS http://127.0.0.1:8642/health
docker --context rootless exec hermes hermes profile list
```

This is a custom integration with a pinned Hermes version. When upgrading, run the offline check against the updated image and verify an owner-only test bot before relying on it.
