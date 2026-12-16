"""Find the user's Anthropic API key, or ask them for it.

Lookup order:
  1. ANTHROPIC_API_KEY environment variable
  2. Key saved earlier in the config file
  3. Ask the user (hidden input), then offer to save it

Config file location:
  Linux/macOS: $XDG_CONFIG_HOME/repo-tldr/config.json  (default ~/.config/repo-tldr/)
  Windows:     %APPDATA%\\repo-tldr\\config.json
Override with TLDR_CONFIG_DIR. The file is created readable only by the user.
"""

from __future__ import annotations

import getpass
import json
import os
import sys
from pathlib import Path
from typing import Callable, Optional

ENV_VAR = "ANTHROPIC_API_KEY"
KEY_PREFIX = "sk-ant-"
KEY_URL = "https://console.anthropic.com/settings/keys"


class ApiKeyError(RuntimeError):
    """No usable API key (none set and can't prompt, or the user cancelled)."""


def config_dir() -> Path:
    if os.environ.get("TLDR_CONFIG_DIR"):
        return Path(os.environ["TLDR_CONFIG_DIR"])
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "repo-tldr"


def config_path() -> Path:
    return config_dir() / "config.json"


def _read_config() -> dict:
    try:
        return json.loads(config_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write_config(data: dict) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    # Create the file with owner-only permissions before writing the secret.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    try:
        os.chmod(path, 0o600)  # in case the file already existed
    except OSError:
        pass


def saved_key() -> Optional[str]:
    key = _read_config().get("anthropic_api_key")
    return key if isinstance(key, str) and key.strip() else None


def save_key(key: str) -> Path:
    data = _read_config()
    data["anthropic_api_key"] = key
    _write_config(data)
    return config_path()


def forget_key() -> bool:
    """Remove the saved key. Returns True if one was removed."""
    data = _read_config()
    if "anthropic_api_key" not in data:
        return False
    del data["anthropic_api_key"]
    if data:
        _write_config(data)
    else:
        config_path().unlink(missing_ok=True)
    return True


def looks_valid(key: str) -> bool:
    return key.startswith(KEY_PREFIX) and len(key) > len(KEY_PREFIX) + 10 and " " not in key


def mask(key: str) -> str:
    return key[:10] + "..." + key[-4:] if len(key) > 16 else "****"


def prompt_for_key(
    ask_secret: Callable[[str], str] = getpass.getpass,
    ask: Callable[[str], str] = input,
    save_default: bool = True,
    attempts: int = 3,
) -> str:
    """Ask the user to paste a key (input is hidden), then offer to save it."""
    print(f"No Anthropic API key found. Create one at {KEY_URL}", file=sys.stderr)
    for _ in range(attempts):
        try:
            key = ask_secret("Paste your API key (input hidden): ").strip()
        except (EOFError, KeyboardInterrupt):
            print(file=sys.stderr)
            raise ApiKeyError("Cancelled. No API key entered.")
        if not key:
            print("Nothing entered. Try again (Ctrl+C to cancel).", file=sys.stderr)
            continue
        if not looks_valid(key):
            print(f"That doesn't look like an Anthropic key (they start with '{KEY_PREFIX}').",
                  file=sys.stderr)
            continue
        break
    else:
        raise ApiKeyError("No valid API key entered.")

    if save_default:
        try:
            answer = ask(f"Save this key to {config_path()} for next time? [Y/n] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            answer = "n"
        if answer in ("", "y", "yes"):
            path = save_key(key)
            print(f"Saved ({mask(key)}) to {path}. Remove it any time with: tldr --forget-key",
                  file=sys.stderr)
    return key


def get_api_key(interactive: Optional[bool] = None) -> str:
    """Return a key from env, saved config, or by asking the user."""
    env = os.environ.get(ENV_VAR, "").strip()
    if env:
        return env
    stored = saved_key()
    if stored:
        return stored
    if interactive is None:
        interactive = sys.stdin.isatty()
    if not interactive:
        raise ApiKeyError(
            f"No API key found. Set {ENV_VAR}, or run 'tldr --set-key' in a terminal to save one."
        )
    return prompt_for_key()