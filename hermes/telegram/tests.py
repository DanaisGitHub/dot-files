"""Offline Telegram transcript, real Hermes provisioner, disposable Docker home."""
import json
import os
import subprocess
import sys
from unittest.mock import patch

from dotenv import dotenv_values
from hermes_cli.config import atomic_config_write, read_user_config_raw

sys.path.insert(0, "/app")
import manager as m
from provision import TOPICS

assert os.environ.get("HERMES_TEST_SANDBOX") == "1" and not (m.ROOT / "config.yaml").exists()
os.umask(0o077)
atomic_config_write(m.ROOT / "config.yaml", {
    "model": {"default": "gpt-6.2-sol", "provider": "openai-codex"},
    "mcp_servers": {"notion": {"url": "https://mcp.notion.com/mcp", "auth": "oauth"}},
})
owner = 12123
primary = 1000000011
secondary = 1000000022
secret = "2912345678:" + "a" * 35
events = []
out = []
restricted = set()
suffix = "b"


def message(uid, text):
    return {"message": {"from": {"id": uid, "is_bot": False}, "chat": {"id": uid, "type": "private"}, "text": text}}


def created(uid, bid, username):
    return {"managed_bot": {"user": {"id": uid, "is_bot": False},
                            "bot": {"id": bid, "is_bot": True, "username": username}}}


def fake(token, method, **params):
    if method == "getUpdates":
        items = events[:]
        events.clear()
        return items
    if method == "sendMessage":
        assert token == secret and params["chat_id"] == owner
        out.append(params)
        return True
    if method == "setManagedBotAccessSettings":
        assert params["is_access_restricted"] and not params["added_user_ids"]
        restricted.add(params["user_id"])
        return True
    if method == "getManagedBotToken":
        assert params["user_id"] in restricted
        return str(params["user_id"]) + ":" + suffix * 35
    if method == "getWebhookInfo":
        return {"url": ""}
    if method == "setMySettings":
        assert params["has_topics_enabled"] and params["allows_users_to_create_topics"]
        return True
    if method == "getMe":
        return {"has_topics_enabled": True, "allows_users_to_create_topics": True}
    raise AssertionError(method)


def pairing_http(url, *, json, timeout):
    method = url.rsplit("/", 1)[1]
    if method == "getMe":
        result = {"username": "TrainerManagerBot", "can_manage_bots": True}
    elif method == "getUpdates":
        assert json["timeout"] == 0
        response = frames.pop(0)
        if isinstance(response, Exception):
            raise response
        return response
    else:
        result = fake(secret, method, **json)
    return m.httpx.Response(200, json={"ok": True, "result": result})


frames = [
    m.httpx.ReadTimeout("do not log " + secret),
    m.httpx.Response(502, text="Bad Gateway"),
    m.httpx.Response(429, json={"ok": False, "parameters": {"retry_after": 12}}),
    m.httpx.Response(200, json={"ok": True, "result": [
        dict(message(654321, "00000001"), update_id=47), dict(message(owner, "00123456"), update_id=48)]}),
]
with patch("manager.getpass", return_value=secret) as prompt, patch("builtins.input", return_value="y"), \
     patch("manager.secrets.randbelow", return_value=123456), patch("builtins.print") as output, \
     patch("manager.time.sleep") as delay, patch("manager.httpx.post", side_effect=pairing_http):
    m.pair()
    assert prompt.call_count == 1 and delay.call_count == 3
    assert delay.call_args.args == (12,) and secret not in str(output.call_args_list)
    assert json.loads(m.STATE.read_text())["owner"] == owner
    assert json.loads(m.STATE.read_text())["offset"] == 49
m.STATE.unlink()
print("PASS: timeout, bad gateway and rate limit recover with one token entry and the same 8-digit code.")

m.api = fake
with patch("manager.getpass", return_value=secret), patch("builtins.input", return_value="y"), \
     patch("manager.secrets.token_urlsafe", return_value="oneoff"), patch("builtins.print"), \
     patch("manager.api", side_effect=lambda token, method, **kw:
           {"username":"TrainerManagerBot", "can_manage_bots":True} if method == "getMe" else fake(token,method,**kw)):
    events.extend([dict(message(654321, "/start"), update_id=45),
                   dict(message(owner, "/start oneoff"), update_id=46)])
    m.pair()
assert json.loads(m.STATE.read_text())["owner"] == owner and m.STATE.stat().st_mode & 0o077 == 0
print("PASS: one-time owner proof, private manager storage.")
state = {"owner": owner, "token": secret, "username": "TrainerManagerBot", "bots": {}, "pending": None}
manager = m.Manager(state)
manager.handle(message(654321, "/start"))
forged = message(owner, "/start")
forged["message"]["forward_origin"] = {"type": "user"}
manager.handle(forged)
group = message(owner, "/new Intruder")
group["message"]["chat"]["type"] = "group"
manager.handle(group)
assert not out and not state["pending"]
manager.handle(message(owner, "/start"))
username = state["pending"]["username"]
assert "/newbot/TrainerManagerBot/" in out[-1]["reply_markup"]["inline_keyboard"][0][0]["url"]
manager.handle(created(654321, primary, username))
manager.handle(created(owner, primary, "UnrelatedBot"))
assert not restricted
manager.handle(created(owner, primary, username))
events.append(dict(message(654321, "/start"), update_id=54))
manager.open_child()
assert not (m.ROOT / ".env").exists()
print("PASS: only owner DMs, matching creator, requested bot and owner Start accepted.")

events.append(dict(message(owner, "/start " + state["pending"]["nonce"]), update_id=55))
manager.open_child()
config = read_user_config_raw(m.ROOT / "config.yaml")
assert "notion" in config["mcp_servers"]
topics = config["platforms"]["telegram"]["extra"]["dm_topics"][0]["topics"]
assert tuple(t["name"] for t in topics) == TOPICS
topics[0]["thread_id"] = 41
atomic_config_write(m.ROOT / "config.yaml", config)
suffix = "c"
manager.handle(created(owner, primary, username))
assert read_user_config_raw(m.ROOT / "config.yaml") == config
assert dotenv_values(m.ROOT / ".env")["TELEGRAM_BOT_TOKEN"] == f"{primary}:" + "c" * 35
print("PASS: default bot, five topics, config preservation and same-bot rotation.")

manager.handle(message(owner, "/new ../invalid"))
assert not state["pending"]
manager.handle(message(owner, "/new Scout research"))
manager.handle(created(owner, secondary, state["pending"]["username"]))
events.append(dict(message(owner, "/start"), update_id=75))
manager = m.Manager(json.loads(m.STATE.read_text()))
manager.open_child()
profile = m.ROOT / "profiles" / f"tg-{secondary}"
config2 = read_user_config_raw(profile / "config.yaml")
assert "web" in config2["platform_toolsets"]["telegram"] and not config2.get("mcp_servers")
assert config2["model"]["provider"] == "openai-codex" and not (profile / "auth.json").exists()
assert (profile / "SOUL.md").read_text().find("Scout") >= 0
assert len(manager.s["bots"]) == 2
assert all(secret not in json.dumps(msg) and "c"*35 not in json.dumps(msg) for msg in out)
for home, bid in ((m.ROOT, primary), (profile, secondary)):
    env = dotenv_values(home / ".env")
    assert env["TELEGRAM_ALLOWED_USERS"] == str(owner) == env["TELEGRAM_HOME_CHANNEL"]
    assert env["TELEGRAM_BOT_TOKEN"].startswith(str(bid) + ":")
    assert (home / ".env").stat().st_mode & 0o077 == 0
    subprocess.run([sys.executable, "-c", """
import os
from dotenv import load_dotenv
load_dotenv(os.environ["HERMES_HOME"] + "/.env")
from gateway.config import load_gateway_config, Platform
cfg = load_gateway_config(strict=True)
tg = cfg.platforms[Platform.TELEGRAM]
assert tg.enabled and tg.token == os.environ["TELEGRAM_BOT_TOKEN"]
assert tg.extra.get("dm_threads") == "per_thread"
from gateway.authz_mixin import GatewayAuthorizationMixin
from gateway.session import SessionSource
class Check(GatewayAuthorizationMixin):
    def _adapter_profile_for_source(self, src): return None
    def _pairing_store_for(self, src): return None
    def _authorization_adapter(self, *a, **k): return None
gate = Check()
gate.config = cfg
gate.adapters = {}
for user, allowed in [("12123", True), ("654321", False)]:
    source = SessionSource(platform=Platform.TELEGRAM, chat_id=user, user_id=user)
    assert gate._is_user_authorized(source) == allowed
if os.environ["HERMES_HOME"] == "/opt/data":
    assert len(tg.extra["dm_topics"][0]["topics"]) == 5
    from hermes_cli.gateway_multiplex_mode import implicit_multiplex_blocker
    blocker = implicit_multiplex_blocker()
    assert not blocker, blocker
"""], env={**os.environ, "HERMES_HOME": str(home)}, check=True)
print("PASS: recovery after restart, separate profiles/tokens, role tools, owner-only settings, Hermes gateway preflight.")
