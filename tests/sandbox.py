"""Keeps a test suite away from the real settings, rules, history and staging.

Every suite calls isolate() with its temp folder before it imports a module of
the app. On Windows the app's folders follow %APPDATA%, which the suites set
themselves. On Linux they follow $XDG_CONFIG_HOME and $XDG_DATA_HOME -- and
the home folder, when one of the two is not set or a folder of an older
version exists there. Without this a suite would read and change
~/.config/simple_organizer and ~/.local/share/simple_organizer.
"""
import os
import sys
from pathlib import Path


def _inside(path: Path, folder: Path) -> bool:
    return path == folder or folder in path.parents


def isolate(base: Path | str) -> None:
    """Point the app's folders into base and stop the suite if that failed."""
    base = Path(base)
    if sys.platform != "win32":
        home = base / "sandbox_home"   # not "home": test_v343 builds its own there
        home.mkdir(parents=True, exist_ok=True)
        # Tk finds the X server's key in the real home folder.
        xauthority = Path.home() / ".Xauthority"
        if "XAUTHORITY" not in os.environ and xauthority.exists():
            os.environ["XAUTHORITY"] = str(xauthority)
        os.environ["HOME"] = str(home)
        for variable, default in (("XDG_CONFIG_HOME", home / ".config"),
                                  ("XDG_DATA_HOME", home / ".local" / "share")):
            value = os.environ.get(variable, "")
            if not (os.path.isabs(value) and _inside(Path(value), base)):
                os.environ[variable] = str(default)

    import utils   # reads the environment when it is asked, not when imported
    folders = [utils.get_data_dir(), utils.get_config_dir()]
    # Modules that were imported before this call already chose their folders.
    for module, name in (("organizer", "DATA_DIR"), ("rules", "RULES_FILE")):
        if module in sys.modules:
            folders.append(getattr(sys.modules[module], name))
    for folder in folders:
        if not _inside(Path(folder), base):
            raise SystemExit(
                f"Test stopped: {folder} is not inside the test folder {base}. "
                "Call sandbox.isolate() before importing a module of the app.")
