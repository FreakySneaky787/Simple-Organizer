"""GUI tests for the fixes from the code review of v3.6.2: a damaged rules.json
and invalid rule entries are shown to the user, automatic runs leave files
alone that are still written, and a Quit that did not happen is forgotten."""
import json, os, shutil, sys, tempfile, threading, time
from pathlib import Path

os.environ["APPDATA"] = tempfile.mkdtemp(prefix="so363_gui_")
APPDATA = Path(os.environ["APPDATA"])
os.environ["XDG_CONFIG_HOME"] = str(APPDATA / "xdg")
ROOT = str(Path(__file__).resolve().parents[1])   # the repository folder
sys.path.insert(0, ROOT)
import sandbox; sandbox.isolate(APPDATA)   # nothing outside the temp folder, also on Linux

fails: list[str] = []
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)

def pump(app, seconds, until=lambda: False):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            if until():   # first: update() on a destroyed window runs its left-over timers
                return True
            app.update()
        except Exception:   # the window was destroyed
            return True
        time.sleep(0.01)
    try:
        return bool(until())
    except Exception:
        return True

import main, autostart, rules

autostart.enable = lambda: None
autostart.disable = lambda: None
autostart.is_enabled = lambda: False
autostart.refresh = lambda: None

# Every notification of the app, whether it is a toast or goes to the tray.
notes: list[tuple[str, str, str]] = []
main.SimpleOrganizerApp._notify = (
    lambda self, title, message, kind="success": notes.append((title, message, kind)))

def warnings_about(text):
    return [n for n in notes if n[2] == "warning" and text in n[1]]

def rule_backups():
    return sorted(rules.RULES_FILE.parent.glob("rules_corrupt_*.json"))

def log_text(app):
    return app._log_box.get("1.0", "end")

RULE = {"name": "Invoices", "enabled": True, "condition_type": "name_pattern",
        "condition_value": "invoice*", "target_folder": "Invoices"}
rules.RULES_FILE.parent.mkdir(parents=True, exist_ok=True)

# ---------- the app starts with a damaged rules.json ----------
rules.RULES_FILE.write_text(json.dumps([RULE])[:-1] + ",]", encoding="utf-8")
app = main.SimpleOrganizerApp()
pump(app, 1.0)
backup = rule_backups()[0].name if rule_backups() else "(no backup)"
check("start with damaged rules: the file is kept as a backup", len(rule_backups()) == 1, rule_backups())
check("start with damaged rules: the user is warned", len(warnings_about(backup)) == 1, notes)
check("start with damaged rules: the log names the backup", backup in log_text(app), log_text(app))
check("start with damaged rules: the Rules tab is empty", app._rules_tree.get_children() == ())

work = APPDATA / "work"
work.mkdir()
(work / "invoice_2026.pdf").write_text("x")
app._folder = work.resolve()
app._approve(app._folder)   # a temp folder counts as unusual

# ---------- a scan finds rules.json damaged while the app runs ----------
rules.RULES_FILE.write_text(json.dumps([RULE]), encoding="utf-8")
app._refresh_rules_tree()
check("(setup) the Rules tab shows the rule", len(app._rules_tree.get_children()) == 1)
for old in rule_backups():
    old.unlink()
notes.clear()
rules.RULES_FILE.write_text("[{ broken", encoding="utf-8")
app._start_scan(confirmed=True)
pump(app, 30, until=lambda: not app._busy_flag)
pump(app, 0.3)
backup = rule_backups()[0].name if rule_backups() else "(no backup)"
check("scan with damaged rules: nothing to organise", app._scan_result is not None
      and app._scan_result.plans == [])
check("scan with damaged rules: the user is warned", len(warnings_about(backup)) == 1, notes)
check("scan with damaged rules: the Rules tab no longer shows the old rule",
      app._rules_tree.get_children() == ())
check("scan with damaged rules: the status does not say there was nothing to do",
      "Nothing to organise" not in app._status_var.get(), app._status_var.get())

# ---------- an entry of rules.json that is not a valid rule ----------
typo = {k: v for k, v in RULE.items() if k != "enabled"} | {"name": "Typo", "enable": True}
rules.RULES_FILE.write_text(json.dumps([RULE, typo]), encoding="utf-8")
notes.clear()
app._refresh_rules_tree()
app._refresh_rules_tree()
pump(app, 1.0)
check("invalid entry: the valid rule is shown", len(app._rules_tree.get_children()) == 1)
check("invalid entry: the user is warned once, not at every refresh",
      len(warnings_about("rules.json")) == 1, notes)
rules.RULES_FILE.write_text(json.dumps([RULE]), encoding="utf-8")
app._refresh_rules_tree()
rules.RULES_FILE.write_text(json.dumps([RULE, typo]), encoding="utf-8")
app._refresh_rules_tree()
pump(app, 1.0)
check("invalid entry: warned again when it comes back after a repair",
      len(warnings_about("rules.json")) == 2, notes)

# ---------- automatic runs leave a file alone that was changed a moment ago ----------
def names(plans):
    return sorted(p.source.name for p in plans)

def wait_idle():
    pump(app, 30, until=lambda: not app._busy_flag)
    pump(app, 0.3)

rules.RULES_FILE.write_text("[]", encoding="utf-8")
auto = (APPDATA / "auto").resolve()
auto.mkdir()
long_ago = time.time() - 3600
(auto / "fresh.iso").write_text("a download that is still running, under its final name")
(auto / "old.pdf").write_text("finished long ago")
os.utime(auto / "old.pdf", (long_ago, long_ago))
app._folder = auto
app._approve(auto)
app._start_scan(confirmed=True)
wait_idle()
check("manual scan: a file changed a moment ago is planned as before",
      names(app._scan_result.plans) == ["fresh.iso", "old.pdf"], names(app._scan_result.plans))
app._run_auto_organize(list(app._scan_result.plans))   # written again since the scan
wait_idle()
check("automatic Organize: the file changed a moment ago stays where it is",
      (auto / "fresh.iso").exists() and (auto / "Documents" / "old.pdf").exists(),
      sorted(p.name for p in auto.iterdir()))

(auto / "older.txt").write_text("also finished long ago")
os.utime(auto / "older.txt", (long_ago, long_ago))
organised: list[list[str]] = []
app._run_auto_organize = lambda plans: organised.append(names(plans))
app._auto_mode = True
app._start_scan(confirmed=True)
wait_idle()
check("automatic scan: only the file that is at rest is organised", organised == [["older.txt"]], organised)

# ---------- Quit during a task, and a dialog is opened before the task has stopped ----------
def alive():
    try:
        return bool(app.winfo_exists())
    except Exception:   # the window was destroyed
        return False

late = (APPDATA / "late").resolve()
late.mkdir()
(late / "report.pdf").write_text("r")
os.utime(late / "report.pdf", (long_ago, long_ago))
app._folder = late
app._approve(late)
release = threading.Event()
real_scan = main.scan_folder
main.scan_folder = lambda **options: (release.wait(20), real_scan(**options))[1]
try:
    app._start_scan(confirmed=True)
    pump(app, 0.2)
    app._quit_app()                  # Quit: the app closes as soon as the scan has stopped ...
    dialog = main._RuleDialog(app)   # ... but the Rules tab stays usable: "Add rule"
    pump(app, 0.3)
    release.set()
    wait_idle()
finally:
    main.scan_folder = real_scan
check("Quit during a scan, dialog opened since: the app stays open and shows the dialog",
      alive() and bool(dialog.winfo_exists()))
if alive():
    dialog.destroy()
    pump(app, 0.3)
    del organised[:]
    app._run_scheduled_organize(force=True)
    wait_idle()
check("... the Quit is forgotten: automatic runs go on", organised == [["report.pdf"]], organised)
if alive():
    app._start_scan(confirmed=True)
    wait_idle()
check("... the Quit is forgotten: the app does not close after the next task", alive())

if alive():
    app._quit_app()
    pump(app, 2.0, until=lambda: not app.winfo_exists())
shutil.rmtree(APPDATA, ignore_errors=True)
print("\nFAILED:" if fails else "\nALL PASSED", fails)
sys.exit(1 if fails else 0)
