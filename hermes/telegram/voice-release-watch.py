"""Notify the private Hermes Development topic of voice milestones or OpenCode updates."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.request import Request, urlopen


HERMES = "NousResearch/hermes-agent"
OPENCODE = "anomalyco/opencode"
VERSION = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+")
HUB = "https://registry.hub.docker.com/v2/repositories/nousresearch/hermes-agent/tags"
STATE = Path.home() / ".local/state/voice-release-watch"


def fetch(url):
    request = Request(url, headers={"User-Agent": "voice-release-watch/1"})
    with urlopen(request, timeout=12) as response:
        return response.read().decode()


def hermes():
    tags = json.loads(fetch(f"{HUB}?page_size=100"))["results"]
    stable = next(t["digest"] for t in tags if t["name"] == "stable")
    version = next(t["name"] for t in tags if stable and t.get("digest") == stable
                   and VERSION.fullmatch(t["name"]))
    source = fetch(f"https://raw.githubusercontent.com/{HERMES}/{version}/speech/voice/live.py")
    ready = ("resolve_codex_runtime_credentials" in source and "realtime/calls" in source
             and "KIND_SUBSCRIPTION" in source)
    return version, ready


def opencode_release():
    release = json.loads(fetch(f"https://api.github.com/repos/{OPENCODE}/releases/latest"))
    version = release["tag_name"]
    if release["draft"] or release["prerelease"] or not VERSION.fullmatch(version):
        raise ValueError("Expected a stable release")
    return release


def check_opencode_update(dry_run):
    installed = subprocess.check_output(
        [Path.home() / ".bun/bin/opencode", "--version"], text=True, timeout=15
    ).strip().removeprefix("opencode ")
    if not VERSION.fullmatch(installed):
        raise ValueError("Unexpected installed OpenCode version")
    latest = opencode_release()["tag_name"]
    print(f"OpenCode installed: {installed}; latest stable: {latest}")
    marker = STATE / "opencode-update.sent"
    if tuple(map(int, latest[1:].split("."))) <= tuple(map(int, installed[1:].split("."))):
        return
    if dry_run or (marker.exists() and marker.read_text().strip() == latest):
        return
    telegram(f"OpenCode update available: {installed} → {latest}\n"
             f"Release notes: https://github.com/{OPENCODE}/releases/tag/{latest}")
    marker.write_text(latest + "\n")


def opencode():
    release = opencode_release()
    version = release["tag_name"]
    source = fetch(f"https://raw.githubusercontent.com/{OPENCODE}/{version}/packages/core/src/voice.ts")
    # A model listing, Console OAuth, dictation or support for a separate key isn't sufficient.
    if "ChatGPT sign-in can't start voice sessions" in source:
        return version, False
    route = re.search(r"gpt-live-[\w.-]+-codex|codex/realtime/calls", source, re.I)
    announcement = re.search(
        r"(?:voice calls?|voice sessions?|gpt-live|live voice) (?:now )?"
        r"(?:works? with|supports?|can use|using|with|via) (?:your |a )?"
        r"(?:chatgpt|codex) (?:subscription|sign-in|oauth|login)",
        (release.get("body") or "").replace("*", ""), re.I)
    return version, bool(route or announcement)


# Only the container reads the bot secret. Empty stdin verifies the destination without posting.
TELEGRAM = """
import json, sys
from urllib.request import Request, urlopen
from dotenv import dotenv_values
from hermes_cli.config import read_user_config_raw

env = dotenv_values('/opt/data/.env', interpolate=False)
owner = env['TELEGRAM_HOME_CHANNEL']
if not owner.isdecimal() or owner != env['TELEGRAM_ALLOWED_USERS'] or env.get('TELEGRAM_ALLOW_ALL_USERS') != 'false':
    sys.exit('Expected a single private owner')
extra = read_user_config_raw()['platforms']['telegram']['extra']
thread, = [int(t['thread_id']) for group in extra['dm_topics'] if str(group['chat_id']) == owner
           for t in group['topics'] if t['name'] == 'Development']
text = sys.stdin.read()
data = {'chat_id': int(owner)}
if text:
    data.update(message_thread_id=thread, text=text, link_preview_options={'is_disabled': True})
method = 'sendMessage' if text else 'getChat'
url = 'https://api.telegram.org/bot' + env['TELEGRAM_BOT_TOKEN'] + '/' + method
req = Request(url, json.dumps(data).encode(), {'Content-Type': 'application/json'})
with urlopen(req, timeout=12) as reply:
    result = json.load(reply)['result']
chat = result['chat'] if text else result
if chat['type'] != 'private' or str(chat['id']) != owner:
    sys.exit('Unexpected Telegram destination')
"""


def telegram(text):
    subprocess.run(
        ["/usr/bin/docker", "--context", "rootless", "exec", "-i", "-u", "hermes", "-w",
         "/opt/hermes", "hermes", "/opt/hermes/.venv/bin/python", "-c", TELEGRAM],
        input=text, text=True, capture_output=True, check=True, timeout=25,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify only; never send or mark alerts")
    parser.add_argument("--opencode-updates", action="store_true", help="check stable CLI updates instead of voice milestones")
    args = parser.parse_args()
    os.umask(0o077)
    STATE.mkdir(parents=True, exist_ok=True)
    lock = (STATE / "lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX)
    if args.check:
        telegram("")
        print("Confirmed private Telegram owner and configured Development topic.")
    if args.opencode_updates:
        check_opencode_update(args.check)
        return 0
    failed = False
    for name, repo, check in [("Hermes Docker", HERMES, hermes), ("OpenCode", OPENCODE, opencode)]:
        marker = STATE / (check.__name__ + ".sent")
        if marker.exists():
            continue
        try:
            version, ready = check()
            print(name, version, "ChatGPT live voice:", "detected" if ready else "pending")
            if ready and not args.check:
                telegram(f"{name} {version} is stable and includes live voice with ChatGPT sign-in. "
                         "Account limits may apply. No automatic upgrade was made.\n"
                         f"https://github.com/{repo}/releases/tag/{version}")
                marker.write_text(version + "\n")
        except Exception as exc:
            print(name, "check or delivery failed:", type(exc).__name__, file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
