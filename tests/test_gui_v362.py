"""GUI tests for v3.6.2: outdated Preview after Trash/Commit (#117), a late
Cancel of an automatic scan (#118), the window restored without a tray
(#121), several messages while hidden (#122), the tray check mark (#123),
Quit while a system dialog is open (#125) and Organize now with an
unorganised Preview (#126)."""
import os, shutil, sys, tempfile, threading, time
from pathlib import Path

os.environ["APPDATA"] = tempfile.mkdtemp(prefix="so362_gui_")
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

import main, autostart
from organizer import FilePlan, ScanResult

autostart.enable = lambda: None
autostart.disable = lambda: None
autostart.is_enabled = lambda: False
autostart.refresh = lambda: None

class FakeTray:
    running = True
    can_notify = True
    def __init__(self): self.notes = []; self.refreshed = 0
    def notify(self, message, title=""): self.notes.append((title, message))
    def refresh(self): self.refreshed += 1
    def stop(self): self.running = False

errors_shown: list[str] = []
main._showerror = lambda title, message, parent: errors_shown.append(message)

def small():
    return ScanResult(plans=[FilePlan(Path("C:/x/a.txt"), Path("C:/x/Documents/a.txt"), "Documents")],
                      total_files=1)

app = main.SimpleOrganizerApp()
app.update()
check("title shows the version", app.title().endswith(f"v{main.APP_VERSION}"), app.title())
work = APPDATA / "work"
work.mkdir()
app._folder = work.resolve()
app._approve(app._folder)   # a temp folder counts as unusual

# ---------- #117 rules changed during Trash or Commit ----------
for name, finish in (("Trash", lambda: app._handle_trash_done([], 0, [])),
                     ("Commit", lambda: app._handle_commit_done([]))):
    app._scan_result = small()
    app._render_scan_result()
    app._task_moves_files = True
    app._set_busy(True)
    app._invalidate_plan("The rules changed")
    check(f"#117 {name}: result kept while the task runs", app._scan_result is not None)
    finish()
    check(f"#117 {name}: outdated Preview dropped afterwards", app._scan_result is None)
    check(f"#117 {name}: and the user is told", "Scan" in app._status_var.get(), app._status_var.get())

# ---------- #118 Cancel pressed after the scan's last check ----------
started: list = []
real_auto = app._run_auto_organize
app._run_auto_organize = lambda plans: started.append(plans)
app._cancel_event = threading.Event()
app._task_moves_files = False
app._set_busy(True)
app._auto_mode = True
app._cancel_task()
app._handle_scan_done(small())   # the scan itself finished without noticing
check("#118 the automatic Organize is not started", started == [], started)
check("#118 reported as cancelled", "cancelled" in app._status_var.get().lower(), app._status_var.get())
app._run_auto_organize = real_auto

# ---------- #121 no tray: restored from the taskbar ----------
app._ensure_tray = lambda: False
app._tray = None
app._tray_on_close.set(True)
app._hidden_hint_shown = True
app._on_close()
pump(app, 0.5)
check("#121 closed: minimised to the taskbar", app._hidden and app.state() == "iconic", app.state())
app._notify("Folder organised", "All files were moved.")
app.deiconify()                  # what the taskbar button does
pump(app, 0.8, until=lambda: not app._hidden and app._toast is not None)
check("#121 restored: no longer counted as hidden", not app._hidden)
check("#121 restored: the waiting message is shown", app._toast is not None and not app._pending_notices)
errors_shown.clear()
app._task_moves_files = False
app._event_queue.put({"type": "error", "value": "Boom"})
pump(app, 0.5, until=lambda: bool(errors_shown))
check("#121 restored: errors open a dialog again", errors_shown == ["Boom"], errors_shown)

# ---------- #122 several messages while hidden ----------
fake = FakeTray()
fake.can_notify = False
app._tray = fake
app._ensure_tray = lambda: True
app._on_close()
pump(app, 0.3)
check("#122 hidden in the tray", app._hidden)
app._notify("Organize finished with errors", "2 files could not be moved.", "warning")
app._notify("Folder organised", "All files were moved.")
check("#122 both messages are kept", len(app._pending_notices) == 2, app._pending_notices)
shown: list = []
real_notify = app._notify
app._notify = lambda *a: shown.append(a)
app._show_from_background()
pump(app, 0.3)
app._notify = real_notify
check("#122 the warning is shown, not the later success",
      len(shown) == 1 and shown[0][0] == "Organize finished with errors" and shown[0][2] == "warning", shown)
check("#122 and it says there was another message", shown and "1 more message" in shown[0][1], shown)

# ---------- #123 tray check mark follows the sidebar ----------
before = fake.refreshed
app._schedule_enabled.set(True)
app._on_schedule_toggle()
check("#123 sidebar toggle refreshes the tray menu", fake.refreshed > before)
app._schedule_enabled.set(False)
app._on_schedule_toggle()

# ---------- #126 Organize now with an unorganised Preview ----------
fake.can_notify = True
app._scan_result = small()
app._render_scan_result()
app._schedule_enabled.set(True)
app._update_schedule_status()
check("#126 sidebar says the runs are waiting", app._schedule_status_var.get().startswith("Waiting"),
      app._schedule_status_var.get())
app._on_close()
pump(app, 0.3)
fake.notes.clear()
app._handle_tray_action("organize")
check("#126 Organize now tells why it did nothing", any("skipped" in t.lower() for t, _ in fake.notes),
      fake.notes)
fake.notes.clear()
app._run_scheduled_organize()
app._run_scheduled_organize()
check("#126 a skipped automatic run is notified once", len(fake.notes) == 1, fake.notes)
app._schedule_pending = True
app._run_scheduled_organize(force=True)
check("#126 Organize now while a run waits is remembered", app._pending_force)
app._schedule_pending = app._pending_force = False
app._schedule_enabled.set(False)
app._on_schedule_toggle()
app._show_from_background()
pump(app, 0.3)

# ---------- #125 Quit while the folder picker is open ----------
app._tray = None
app._native_dialog = True
app._quit_app()
pump(app, 0.3)
check("#125 Quit waits for the system dialog", app.winfo_exists() and app._quit_after_dialog)
app._native_dialog_closed()
gone = pump(app, 2.0, until=lambda: not app.winfo_exists())
check("#125 and quits when it has closed", gone)

shutil.rmtree(APPDATA, ignore_errors=True)
print("\nFAILED:" if fails else "\nALL PASSED", fails)
sys.exit(1 if fails else 0)
