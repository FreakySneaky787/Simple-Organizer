"""The test suites must never read or change the real settings, rules, history
or staging -- also on Linux, where the app does not use %APPDATA% (see sandbox.py)."""
import json, os, shutil, site, subprocess, sys, tempfile
from pathlib import Path

BASE = Path(tempfile.mkdtemp(prefix="so_sandbox_"))
HERE = Path(__file__).resolve().parent
ROOT = str(HERE.parent)   # the repository folder

fails: list[str] = []
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)

def python(code: str, env: dict) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=ROOT)

def inside(path: str, folder: Path) -> bool:
    return Path(path) == folder or folder in Path(path).parents

if sys.platform == "win32":
    print("SKIP (on Windows the app's folders follow %APPDATA%, which every suite sets)")
else:
    # A developer's computer: the app is installed and has data in the home folder.
    home = BASE / "home"
    for d in (home / ".config" / "simple_organizer", home / ".local" / "share" / "simple_organizer"):
        d.mkdir(parents=True)
    (home / ".config" / "simple_organizer" / "rules.json").write_text("[]")
    developer = {k: v for k, v in os.environ.items()
                 if k not in ("XDG_CONFIG_HOME", "XDG_DATA_HOME")}
    developer["HOME"] = str(home)

    # ---------- a suite started on its own: python tests/test_x.py ----------
    suite_dir = BASE / "suite"
    header = (
        "import json, os, sys\n"
        "from pathlib import Path\n"
        f"APPDATA = Path({str(suite_dir)!r})\n"
        "os.environ['APPDATA'] = str(APPDATA)\n"
        f"sys.path.insert(0, {ROOT!r}); sys.path.insert(0, {str(HERE)!r})\n")
    run = python(header + (
        "APPDATA.mkdir()\n"
        "import sandbox; sandbox.isolate(APPDATA)\n"
        "import organizer, rules, config, utils\n"
        "found = {'data': str(organizer.DATA_DIR), 'rules': str(rules.RULES_FILE),\n"
        "         'settings': str(config.get_settings_path())}\n"
        "del os.environ['XDG_CONFIG_HOME'], os.environ['XDG_DATA_HOME']   # test_v343 and test_v345 do\n"
        "found.update(config_unset=str(utils.get_config_dir()), data_unset=str(utils.get_data_dir()))\n"
        "print(json.dumps(found))\n"), developer)
    try:
        found = json.loads(run.stdout)
    except ValueError:
        found = {}
    check("a suite run on its own starts", run.returncode == 0 and bool(found), run.stderr[-600:])
    for what in ("data", "rules", "settings", "config_unset", "data_unset"):
        check(f"its {what} folder is in the temp folder, not in the home folder",
              what in found and inside(found[what], suite_dir) and not inside(found[what], home),
              found.get(what))

    # ---------- a suite that imports the app too early is stopped ----------
    early_dir = BASE / "early"
    run = python(header.replace(repr(str(suite_dir)), repr(str(early_dir))) + (
        "APPDATA.mkdir()\n"
        "import organizer\n"
        "import sandbox; sandbox.isolate(APPDATA)\n"
        "print('went on')\n"), developer)
    check("a suite that imported the app before isolate() is stopped",
          run.returncode != 0 and "went on" not in run.stdout, run.stdout + run.stderr[-300:])
    check("and is told which folder is the real one", str(home) in run.stderr, run.stderr[-300:])

    # ---------- run_all.py starts every suite away from the home folder ----------
    sys.path.insert(0, str(HERE))
    import run_all
    all_dir = BASE / "run_all"
    all_dir.mkdir()
    run = python(
        f"import json, site, sys; sys.path.insert(0, {ROOT!r}); import utils\n"
        "print(json.dumps({'config': str(utils.get_config_dir()), 'data': str(utils.get_data_dir()),\n"
        "                  'userbase': site.getuserbase()}))\n",
        run_all.child_env(all_dir, developer))
    try:
        found = json.loads(run.stdout)
    except ValueError:
        found = {}
    for what in ("config", "data"):
        check(f"run_all: the {what} folder is in its temp folder",
              what in found and inside(found[what], all_dir) and not inside(found[what], home),
              found.get(what) or run.stderr[-300:])
    check("run_all: packages installed with pip --user are still found",
          found.get("userbase") == site.getuserbase(), (found.get("userbase"), site.getuserbase()))

shutil.rmtree(BASE, ignore_errors=True)
print("\nFAILED:" if fails else "\nALL PASSED", fails)
sys.exit(1 if fails else 0)
