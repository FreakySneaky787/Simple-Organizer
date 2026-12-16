# config.py
"""Persistent user settings for Simple Organizer.

Storage:
  Linux/macOS : ~/.config/simple_organizer/settings.json
  Windows     : %APPDATA%/simple_organizer/settings.json

A missing file gives DEFAULT_SETTINGS. A damaged file is moved aside
(settings_corrupt_<time>.json) before the defaults are used; a file that exists
but cannot be read (locked by a virus scanner or backup tool) is never saved
over in that session (#115). load_problem() tells the app what happened.
"""

import copy
import json
import math
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from utils import atomic_write_text, get_config_dir

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------

DEFAULT_SETTINGS: dict = {
    "last_folder":               "",      # last selected directory (str path)
    "staging_mode":              False,   # staging checkbox state
    "dark_mode":                 False,   # theme toggle state
    "window_width":              980,     # saved window width (normal, not maximised)
    "window_height":             720,     # saved window height (normal, not maximised)
    "window_x":                  None,    # saved window position, None = let the OS decide
    "window_y":                  None,
    "window_maximized":          False,   # window was maximised when the app closed
    "approved_folders":          [],      # unusual folders the user agreed to organise
    "schedule_enabled":          False,   # auto-organise on/off
    "schedule_interval_minutes": 60,      # auto-organise interval in minutes
    "use_subcategories":         False,   # granular sub-folder sorting
    "recursive":                 False,   # scan subdirectories
    "include_hidden":            False,   # include hidden files
    "max_depth":                 5,       # max recursion depth
    "max_dirs":                  10000,   # max directories before abort
    "scan_timeout":              30.0,    # scan wall-clock timeout in seconds
    "excluded_files":            [],      # files of last_folder set to "Don't move" (normcase'd)
    "remove_empty_dirs":         True,    # remove folders a recursive Organize emptied (#87)
    "tray_on_close":             False,   # closing the window keeps the app running in the tray
    "tray_hint_shown":           False,   # the "still running in the tray" hint was shown once
}


# ---------------------------------------------------------------------------
# Path
# ---------------------------------------------------------------------------

def get_settings_path() -> Path:
    """Return the platform-appropriate path to settings.json."""
    cfg_dir = get_config_dir()
    cfg_dir.mkdir(parents=True, exist_ok=True)
    return cfg_dir / "settings.json"


# ---------------------------------------------------------------------------
# Load / Save
# ---------------------------------------------------------------------------

def _coerce(key: str, value: Any) -> Any:
    """Return value if it has the type of the default for key, else the default.

    Protects the app from hand-edited files: "max_depth": "x" or
    "dark_mode": "false" must not crash the start or flip a switch.
    """
    default = DEFAULT_SETTINGS[key]
    if default is None:   # optional whole number (window position)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            return None
        return int(value)
    if isinstance(default, list):   # list of strings
        if isinstance(value, list) and all(isinstance(v, str) for v in value):
            return list(value)
        return []
    if isinstance(default, bool):
        return value if isinstance(value, bool) else default
    if isinstance(default, (int, float)):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return default
        if not math.isfinite(value):
            return default
        return int(value) if isinstance(default, int) else float(value)
    if isinstance(default, str):
        return value if isinstance(value, str) else default
    return value


# Set by load_settings(): a message for the user when settings.json could not
# be used, and whether saving must be refused because the real file is still
# in place and unread.
_load_problem: str | None = None
_save_blocked = False


def load_problem() -> str | None:
    """Why the last load_settings() used defaults for an existing file, or None."""
    return _load_problem


def saving_blocked() -> bool:
    """True while save_settings() refuses to write (see load_settings)."""
    return _save_blocked


def _backup_corrupt(path: Path) -> Path | None:
    """Move a damaged settings.json aside, never over an older backup."""
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    backup = path.with_name(f"settings_corrupt_{stamp}.json")
    counter = 1
    while backup.exists():
        backup = path.with_name(f"settings_corrupt_{stamp}_{counter}.json")
        counter += 1
    try:
        path.replace(backup)
        return backup
    except OSError:
        return None


def load_settings() -> dict:
    """Load settings from disk. Returns defaults on a missing or damaged file.

    A file that cannot be read is retried briefly; if it stays unreadable, or
    a damaged file cannot be moved aside, save_settings() refuses to write
    until the next start, so the user's settings are not replaced by defaults.
    """
    global _load_problem, _save_blocked
    _load_problem, _save_blocked = None, False
    # deepcopy: the defaults contain a list that must never be shared or mutated.
    merged = copy.deepcopy(DEFAULT_SETTINGS)
    try:
        path = get_settings_path()
    except Exception:  # noqa: BLE001
        return merged
    raw = None
    for attempt in range(5):
        try:
            raw = path.read_bytes()
            break
        except FileNotFoundError:
            return merged
        except OSError as exc:
            if attempt == 4:
                _save_blocked = True
                _load_problem = (f"{path} could not be read ({exc}). Default settings are "
                                 "used and changes are not saved until the next start.")
                return merged
            time.sleep(0.1)
    try:
        data = json.loads(raw.decode("utf-8-sig"))   # BOM: Notepad, PowerShell
        if not isinstance(data, dict):
            raise ValueError("not a JSON object")
    except ValueError:   # also UnicodeDecodeError
        backup = _backup_corrupt(path)
        if backup is None:
            _save_blocked = True
            _load_problem = (f"{path} is damaged and could not be moved aside. Default "
                             "settings are used and changes are not saved until the next start.")
        else:
            _load_problem = (f"{path} was damaged and was kept as {backup.name}. "
                             "Default settings are used.")
        return merged
    for key, value in data.items():
        try:
            merged[key] = _coerce(key, value) if key in DEFAULT_SETTINGS else value
        except Exception:  # noqa: BLE001 -- one odd value must not drop the others
            continue
    return merged


def save_settings(settings: dict) -> bool:
    """Write settings dict to disk. Returns False on any write error, and
    while the file on disk could not be read at start (#115)."""
    if _save_blocked:
        return False
    try:
        atomic_write_text(get_settings_path(), json.dumps(settings, indent=2))
        return True
    except Exception:  # noqa: BLE001
        return False
