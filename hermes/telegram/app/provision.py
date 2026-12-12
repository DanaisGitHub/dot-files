"""Install one verified bot into the current Hermes home. Input is a private pipe."""
import json
import logging
import os
import re
import sys
from pathlib import Path

from dotenv import dotenv_values
from gateway.pairing import PairingStore
from hermes_cli.config import (
    _env_write_lock, atomic_config_write, read_user_config_raw, save_env_value,
)
from hermes_cli.profiles import create_profile, get_profile_dir

TOPICS = ("Personal", "Development", "Notion", "Research", "Projects")
ROLES = {
    "chat": ("Help with everyday questions and writing.", ["memory", "todo"]),
    "research": ("Research questions, give sources and flag uncertainty.", ["memory", "todo", "web"]),
    "planner": ("Turn objectives into plans and keep track of tasks.", ["memory", "todo", "cronjob"]),
}


def install(owner, bot, token):
    if type(owner) is not int or owner <= 0 or type(bot["id"]) is not int or bot["id"] <= 0:
        raise ValueError("Invalid identity")
    if not re.fullmatch(rf'{bot["id"]}:[a-zA-Z0-9_-]{{30,}}', token):
        raise ValueError("Unexpected bot token")
    home = Path(os.environ["HERMES_HOME"])
    profile = bot["profile"]
    if profile == "default":
        if PairingStore().list_approved("telegram"):
            raise ValueError("Existing Telegram identities")
    else:
        if profile != f'tg-{bot["id"]}' or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,17}', bot["name"]):
            raise ValueError("Invalid profile")
        purpose, tools = ROLES[bot["role"]]
        home = get_profile_dir(profile)
        if not home.exists():
            create_profile(profile, no_alias=True, no_skills=True, description=purpose,
                           soul=f'You are {bot["name"]}. {purpose}\n')
        elif not (home / "config.yaml").is_file():
            raise ValueError("Unrecognized profile directory")
    path = home / "config.yaml"
    env = home / ".env"
    with _env_write_lock(env):
        values = dotenv_values(env, interpolate=False) if env.exists() else {}
        old = values.get("TELEGRAM_BOT_TOKEN") or ""
        if old and old.split(":")[0] != str(bot["id"]):
            raise ValueError("A different bot is already connected")
        if (values.get("TELEGRAM_ALLOWED_USERS") or str(owner)) != str(owner):
            raise ValueError("Conflicting owner")
        for key in ("GATEWAY_ALLOW_ALL_USERS", "GATEWAY_ALLOWED_USERS", "TELEGRAM_ALLOW_ALL_USERS",
                    "TELEGRAM_ALLOW_BOTS", "TELEGRAM_GROUP_ALLOWED_CHATS", "TELEGRAM_GROUP_ALLOWED_USERS",
                    "TELEGRAM_WEBHOOK_URL"):
            if (values.get(key) or "").lower() not in ("", "false", "0", "no"):
                raise ValueError("Conflicting access or delivery settings")
        if not old:
            config = read_user_config_raw(path)
            if not config.get("model", {}).get("default"):
                raise ValueError("No model selected")
            tg = config.setdefault("platforms", {}).setdefault("telegram", {})
            if tg.get("token"):
                raise ValueError("An existing Telegram token was found")
            tg["enabled"] = True
            extra = tg.setdefault("extra", {})
            extra["dm_threads"] = "per_thread"
            if profile == "default":
                extra.setdefault("dm_topics", [{"chat_id": owner, "topics": [{"name": n} for n in TOPICS]}])
            else:
                config.setdefault("platform_toolsets", {})["telegram"] = tools
            atomic_config_write(path, config)
        # The gateway can notice a file change at any time. Publish the token last.
        for key, value in (("TELEGRAM_ALLOWED_USERS", str(owner)), ("TELEGRAM_HOME_CHANNEL", str(owner)),
                           ("TELEGRAM_ALLOW_ALL_USERS", "false"), ("TELEGRAM_ALLOW_BOTS", "false"),
                           ("TELEGRAM_BOT_TOKEN", token)):
            if values.get(key) != value:
                save_env_value(key, value, env_path=env)
            if dotenv_values(env, interpolate=False).get(key) != value:
                raise ValueError("Could not verify saved settings")


if __name__ == "__main__":
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    try:
        install(**json.load(sys.stdin))
    except Exception as exc:
        sys.exit(f"Profile installation failed ({type(exc).__name__}).")
