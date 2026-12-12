"""Private Telegram control bot. Only this process consumes the manager's updates."""
import fcntl
import json
import logging
import os
import re
import secrets
import subprocess
import sys
import time
from getpass import getpass
from pathlib import Path
from urllib.parse import quote_plus

import httpx

STATE = Path("/control/manager.json")
ROOT = Path(os.environ["HERMES_HOME"])
TOKEN = re.compile(r"[1-9][0-9]*:[A-Za-z0-9_-]{30,}")
USER = re.compile(r"[a-zA-Z][a-zA-Z0-9_]{3,31}")
NAME = re.compile(r"[a-zA-Z][a-zA-Z0-9_]{0,17}")
HELP = ("Private assistant manager\n/bots — check your bots\n/new Name [chat|research|planner] — create an assistant"
        "\nExample: /new Scout research\n/retry — resume setup\n/cancel — forget the current request")


class Problem(Exception):
    """Only messages safe to display to the operator belong here."""


class APIError(Problem):
    pass


class TemporaryAPIError(APIError):
    def __init__(self, method, reason, retry_after=2):
        super().__init__(f"Telegram {method} interrupted ({reason}).")
        self.retry_after = retry_after


def api(token, method, **params):
    try:
        response = httpx.post(f"https://api.telegram.org/bot{token}/{method}", json=params,
                              timeout=params.get("timeout", 0) + 15)
    except httpx.HTTPError as exc:
        # The exception text can contain the credential in the request URL.
        raise TemporaryAPIError(method, type(exc).__name__) from None
    if response.status_code >= 500 or response.status_code == 408:
        raise TemporaryAPIError(method, f"HTTP {response.status_code}")
    try:
        data = response.json()
    except ValueError:
        raise TemporaryAPIError(method, f"non-JSON HTTP {response.status_code}") from None
    if response.status_code == 429:
        raise TemporaryAPIError(method, "rate limit", data.get("parameters", {}).get("retry_after", 5))
    if response.status_code == 409 and method == "getUpdates":
        raise APIError("Another service is reading this bot. Stop that connection before retrying.")
    if not data.get("ok"):
        raise APIError(f"Telegram rejected {method} (HTTP {response.status_code}).")
    return data["result"]


def save(state):
    tmp = STATE.with_suffix(".new")
    with tmp.open("w") as f:
        json.dump(state, f)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(STATE)


def private_sender(message):
    sender, chat = message.get("from", {}), message.get("chat", {})
    uid = sender.get("id")
    if (type(uid) is int and uid > 0 and sender.get("is_bot") is False
            and chat.get("type") == "private" and chat.get("id") == uid
            and not any(k in message for k in ("forward_origin", "via_bot", "sender_chat", "business_connection_id"))):
        return uid
    return None


def updates(token, offset, timeout, manager=False):
    return api(token, "getUpdates", offset=offset, timeout=timeout,
               allowed_updates=["message", "managed_bot"] if manager else ["message"])


def pairing_updates(token, offset, deadline):
    # Short reads also work through networks that close idle long-poll connections.
    failures = 0
    while time.monotonic() < deadline:
        try:
            batch = updates(token, offset, 0, manager=True)
        except TemporaryAPIError as exc:
            if not failures:
                print(exc, "Reconnecting automatically. Keep using this link.")
            failures += 1
            time.sleep(max(exc.retry_after, min(10, failures * 2)))
            continue
        if failures:
            print("Telegram reconnected.")
            failures = 0
        if not batch:
            time.sleep(2)
        for update in batch:
            offset = update["update_id"] + 1
            yield update, offset


def pair():
    from dotenv import dotenv_values
    from hermes_cli.telegram_managed_bot import print_qr_code

    if STATE.exists():
        print("Already paired. Starting the saved manager.")
        return
    if dotenv_values(ROOT / ".env", interpolate=False).get("TELEGRAM_BOT_TOKEN"):
        raise Problem("Hermes already has a Telegram bot. Review it before setting up a manager.")
    print("Already created a manager? In @BotFather use /mybots → select it → API Token.")
    print("Otherwise use /newbot to create a dedicated manager. Paste just its token below.")
    while True:
        token = getpass("Manager bot token (hidden): ").strip()
        if not TOKEN.fullmatch(token):
            print("Copy the entire token, including the number and colon. Pasted text stays invisible.")
            continue
        try:
            me = api(token, "getMe")
            if not USER.fullmatch(me["username"]) or api(token, "getWebhookInfo").get("url"):
                raise Problem("Use a fresh manager bot without a webhook.")
            break
        except APIError as exc:
            print(exc, "Check the token or retry.")
    if not me.get("can_manage_bots"):
        try:
            api(token, "setMySettings", can_manage_bots=True, can_join_groups=False)
        except APIError:
            pass
        while not api(token, "getMe").get("can_manage_bots"):
            input("In BotFather's Mini App, choose this bot and enable Bot Management Mode. Press Enter to check. ")
    print(f"\nPair only your account with @{me['username']}. Keep the QR code and link private.")
    offset = 0
    while True:
        nonce = secrets.token_urlsafe(20)
        code = f"{secrets.randbelow(100_000_000):08d}"
        print_qr_code(f"https://t.me/{me['username']}?start={nonce}")
        print(f"Open the link and tap Start, OR send these 8 digits to @{me['username']}: {code}")
        print("Waiting for your message. Return here to confirm your account.")
        deadline = time.monotonic() + 600
        for update, offset in pairing_updates(token, offset, deadline):
            message = update.get("message", {})
            owner = private_sender(message)
            if owner and message.get("text", "").strip() in (f"/start {nonce}", code):
                handle = message["from"].get("username", "")
                print(f"Telegram account: @{handle} (ID {owner})")
                if input("Is that your account? [y/N] ").strip().lower() != "y":
                    print("Account not saved. Generating a new code.")
                    break
                save({"token": token, "username": me["username"], "owner": owner, "offset": offset,
                      "bots": {}, "pending": None, "welcome": True})
                print("Owner saved. Continue in Telegram.")
                return
        else:
            print("Link expired. Generating a new code.")


def install(owner, bot, token):
    # Do not place the token in process arguments, stdout or an inherited environment.
    result = subprocess.run([sys.executable, str(Path(__file__).with_name("provision.py"))],
                            input=json.dumps(dict(owner=owner, bot=bot, token=token)), text=True,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
    if result.returncode:
        raise Problem("Hermes could not save the profile. Check for an existing bot, model or access settings.")


def status(bot):
    try:
        gateway = json.loads((ROOT / "gateway_state.json").read_text())
        key = "telegram" if bot["profile"] == "default" else bot["profile"] + ":telegram"
        if gateway.get("gateway_state") != "running":
            return "gateway offline"
        return gateway.get("platforms", {}).get(key, {}).get("state", "waiting for Hermes")
    except (OSError, ValueError):
        return "gateway status unavailable"


class Manager:
    def __init__(self, state):
        self.s = state
        self.token, self.owner = state["token"], state["owner"]

    def tell(self, text, label=None, url=None):
        extra = {"reply_markup": {"inline_keyboard": [[{"text": label, "url": url}]]}} if url else {}
        api(self.token, "sendMessage", chat_id=self.owner, text=text, **extra)

    def request(self, name, role):
        if self.s["pending"]:
            return self.resume()
        username = f"{name}_{secrets.token_hex(4)}Bot"
        self.s["pending"] = {"name": name, "role": role, "username": username, "stage": "create"}
        save(self.s)
        self.resume()

    def resume(self):
        p = self.s["pending"]
        if not p:
            if not self.s["bots"]:
                return self.request("Hermes", "primary")
            return self.tell(HELP)
        p.pop("paused", None)
        if p["stage"] == "create":
            url = f"https://t.me/newbot/{self.s['username']}/{p['username']}?name={quote_plus(p['name'])}"
            self.tell(f"Confirm creation in Telegram. Keep the suggested username @{p['username']} so I can match it.",
                      "Create " + p["name"], url)
        elif p["stage"] == "open":
            self.tell(f"Open @{p['username']} and tap Start to connect it to Hermes.",
                      "Open " + p["name"], f"https://t.me/{p['username']}?start={p['nonce']}")
        elif p["stage"] == "configure":
            self.configure()
        elif p["stage"] == "install":
            self.activate()

    def command(self, text):
        parts = text.split()
        if not parts:
            return
        cmd = parts[0].lower().split("@")[0]
        if cmd in ("/start", "/retry"):
            self.resume()
        elif cmd == "/bots":
            lines = [f"{b['name']} · {b['role']} · {status(b)}\nhttps://t.me/{b['username']}"
                     for b in self.s["bots"].values()]
            if self.s["pending"]:
                lines.append(f"Pending: {self.s['pending']['name']} — /retry or /cancel")
            self.tell("\n\n".join(lines) or "Send /start to create your main assistant.")
        elif cmd == "/cancel":
            if self.s["pending"] and self.s["pending"]["stage"] == "install":
                return self.tell("Installation has started. Send /retry to finish it.")
            self.s["pending"] = None
            save(self.s)
            self.tell("Pending setup cleared. Telegram bots already created remain in BotFather.")
        elif cmd == "/new":
            if not self.s["bots"] or self.s["pending"]:
                return self.resume()
            role = parts[2].lower() if len(parts) == 3 else "chat"
            if (len(parts) not in (2, 3) or not NAME.fullmatch(parts[1])
                    or role not in ("chat", "research", "planner")):
                return self.tell("Use /new Name [chat|research|planner]. One word, 1–18 letters/digits/_, starting with a letter.")
            if any(b["name"].lower() == parts[1].lower() for b in self.s["bots"].values()):
                return self.tell("Name already in use. See /bots.")
            self.request(parts[1], role)
        else:
            self.tell(HELP)

    def managed(self, event):
        creator, child = event.get("user", {}), event.get("bot", {})
        bid, username = child.get("id"), child.get("username", "")
        if (creator.get("id") != self.owner or creator.get("is_bot") is not False
                or child.get("is_bot") is not True or type(bid) is not int or bid <= 0
                or not USER.fullmatch(username) or str(bid) == self.token.split(":")[0]):
            return
        existing = self.s["bots"].get(str(bid))
        if existing:
            token = self.get_token(bid)
            install(self.owner, existing, token)
            existing["username"] = username
            save(self.s)
            return
        p = self.s["pending"]
        if not p or p["stage"] != "create":
            return
        if username.lower() != p["username"].lower():
            return self.tell("Username did not match. Send /retry and use the suggested username.")
        p.update(id=bid, username=username, stage="configure",
                 profile="default" if p["role"] == "primary" else f"tg-{bid}")
        save(self.s)
        self.configure()

    def get_token(self, bid):
        api(self.token, "setManagedBotAccessSettings", user_id=bid, is_access_restricted=True, added_user_ids=[])
        token = api(self.token, "getManagedBotToken", user_id=bid)
        if not TOKEN.fullmatch(token) or not token.startswith(f"{bid}:"):
            raise Problem("Telegram did not return the expected bot.")
        return token

    def configure(self):
        p = self.s["pending"]
        token = self.get_token(p["id"])
        if api(token, "getWebhookInfo").get("url"):
            raise Problem("This bot has an existing webhook.")
        if p["role"] == "primary":
            try:
                api(token, "setMySettings", has_topics_enabled=True, allows_users_to_create_topics=True,
                    has_topic_sidebar=True, can_join_groups=False)
            except APIError:
                pass
            me = api(token, "getMe")
            if not (me.get("has_topics_enabled") and me.get("allows_users_to_create_topics")):
                raise Problem(f"Enable Threaded Mode and allow users to create threads in BotFather for @{p['username']}.")
        p.update(stage="open", token=token, nonce=secrets.token_urlsafe(18), offset=0)
        save(self.s)
        self.resume()

    def open_child(self):
        p = self.s["pending"]
        start_offset = p["offset"]
        for update in updates(p["token"], p["offset"], 0):
            p["offset"] = update["update_id"] + 1
            msg = update.get("message", {})
            if private_sender(msg) == self.owner and msg.get("text") in ("/start", "/start " + p["nonce"]):
                # Acknowledge Start before handing polling to Hermes. Never poll an installed child.
                p["stage"] = "install"
                save(self.s)
                updates(p["token"], p["offset"], 0)
                return self.activate()
        if p["offset"] != start_offset:
            save(self.s)

    def activate(self):
        p = self.s["pending"]
        bot = {k: p[k] for k in ("id", "profile", "name", "role", "username")}
        install(self.owner, bot, p["token"])
        self.s["bots"][str(bot["id"])] = bot
        self.s["pending"] = None
        save(self.s)
        hint = (" Open a topic and send Hello. Use /topic in your Hermes chat for new conversations."
                if bot["role"] == "primary" else " Send Hello in the new chat.")
        self.tell(f"Saved @{bot['username']}. Check /bots for connected status.{hint}",
                  "Open " + bot["name"], f"https://t.me/{bot['username']}")

    def handle(self, update):
        msg = update.get("message", {})
        if private_sender(msg) == self.owner:
            self.command(msg.get("text", ""))
        elif "managed_bot" in update:
            self.managed(update["managed_bot"])

    def run(self):
        while True:
            try:
                if self.s.get("welcome"):
                    try:
                        api(self.token, "setMyCommands", commands=[
                            {"command": c, "description": d} for c, d in
                            (("new", "Create an assistant"), ("bots", "List assistants"), ("help", "Usage"),
                             ("retry", "Resume setup"), ("cancel", "Clear pending setup"))])
                    except APIError as exc:
                        print(exc)
                    self.resume()
                    self.s.pop("welcome")
                    save(self.s)
                p = self.s["pending"]
                active = p and not p.get("paused")
                if active and p["stage"] == "open":
                    self.open_child()
                elif active and p["stage"] in ("configure", "install"):
                    self.resume()
                wait = 2 if active and p["stage"] == "open" else 5
                try:
                    batch = updates(self.token, self.s["offset"], wait, True)
                except TemporaryAPIError as exc:
                    print(exc)
                    time.sleep(exc.retry_after)
                    continue
                except APIError as exc:
                    print(exc)
                    time.sleep(5)
                    continue
                for update in batch:
                    self.s["offset"] = update["update_id"] + 1
                    try:
                        self.handle(update)
                    finally:
                        save(self.s)
            except (Problem, subprocess.TimeoutExpired) as exc:
                reason = str(exc) if isinstance(exc, Problem) else "Profile installation timed out."
                print(reason)
                if self.s["pending"]:
                    self.s["pending"]["paused"] = True
                    save(self.s)
                    try:
                        self.tell(reason + " Send /retry to resume.")
                    except APIError:
                        pass
                time.sleep(5)


def main():
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    if sys.argv[1:] == ["pair"]:
        with STATE.with_suffix(".pair-lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            pair()
        return
    if sys.argv[1:] != ["run"] or not STATE.is_file():
        raise Problem("Run setup to pair your private manager.")
    with STATE.with_suffix(".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        print("Starting owner-only Telegram manager.")
        Manager(json.loads(STATE.read_text())).run()


if __name__ == "__main__":
    try:
        main()
    except Problem as exc:
        sys.exit(str(exc))
    except (KeyboardInterrupt, EOFError):
        sys.exit("Setup canceled.")
    except Exception as exc:
        sys.exit(f"Manager stopped ({type(exc).__name__}).")
