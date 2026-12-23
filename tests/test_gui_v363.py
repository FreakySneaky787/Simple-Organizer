"""GUI tests for the fixes from the code review of v3.6.2: a damaged rules.json
and invalid rule entries are shown to the user."""
import json, os, shutil, sys, tempfile, time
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
            app.update()
            if until():
                return True
        except Exception:   # the window was destroyed
            return True
        time.sleep(0.01)
    return False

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

app._quit_app()
pump(app, 2.0, until=lambda: not app.winfo_exists())
shutil.rmtree(APPDATA, ignore_errors=True)
print("\nFAILED:" if fails else "\nALL PASSED", fails)
sys.exit(1 if fails else 0)
