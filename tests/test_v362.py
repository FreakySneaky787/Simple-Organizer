"""Core tests for v3.6.2: unreadable settings (#115), failed history write
(#116), Undo of a replaced file (#119), dangling symlinks (#120), tray
notifications before the icon is ready (#124), disabled login entry on
Windows (#127) and the Linux Exec line (#128)."""
import json, os, shutil, sys, tempfile, threading, time
from pathlib import Path

APPDATA = Path(tempfile.mkdtemp(prefix="so362_"))
os.environ["APPDATA"] = str(APPDATA)
os.environ["XDG_CONFIG_HOME"] = str(APPDATA / "xdg")
ROOT = str(Path(__file__).resolve().parents[1])   # the repository folder
sys.path.insert(0, ROOT)
import sandbox; sandbox.isolate(APPDATA)   # nothing outside the temp folder, also on Linux

fails: list[str] = []
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)

import config, organizer, autostart, tray, utils

def fresh(*parts):
    d = APPDATA.joinpath("w", *parts)
    d.mkdir(parents=True)
    return d.resolve()

# ---------- #115 settings that cannot be read ----------
path = config.get_settings_path()
good = dict(config.DEFAULT_SETTINGS, excluded_files=["c:\\x\\keep.txt"], schedule_enabled=True)
path.write_text(json.dumps(good), encoding="utf-8")
check("#115 normal file loads", config.load_settings()["excluded_files"] == ["c:\\x\\keep.txt"]
      and config.load_problem() is None)

real_read = Path.read_bytes
def locked(self):
    if self == path:
        raise PermissionError(32, "The process cannot access the file")
    return real_read(self)
Path.read_bytes = locked
try:
    s = config.load_settings()
finally:
    Path.read_bytes = real_read
check("#115 locked file: defaults are used", s["excluded_files"] == [])
check("#115 locked file: the problem is reported", bool(config.load_problem()) and config.saving_blocked())
check("#115 locked file: saving does not overwrite it", config.save_settings(s) is False
      and json.loads(path.read_text(encoding="utf-8"))["excluded_files"] == ["c:\\x\\keep.txt"])

path.write_text('{"excluded_files": ["a"', encoding="utf-8")   # truncated
s = config.load_settings()
backups = list(path.parent.glob("settings_corrupt_*.json"))
check("#115 damaged file is kept as a backup", len(backups) == 1
      and backups[0].read_text(encoding="utf-8") == '{"excluded_files": ["a"', backups)
check("#115 damaged file: reported, saving allowed", bool(config.load_problem())
      and not config.saving_blocked() and config.save_settings(s))
path.unlink()
config.load_settings()
check("#115 missing file is no problem", config.load_problem() is None and not config.saving_blocked())

# ---------- #116 failed history write ----------
d = fresh("hist")
(d / "old.pdf").write_text("old")
organizer.organise_files(organizer.scan_folder(d).plans)
(d / "new.jpg").write_text("new")
real_write = organizer.atomic_write_text
def full_disk(p, text):
    if Path(p).parent == organizer.HISTORY_DIR:
        raise OSError(28, "No space left on device")
    return real_write(p, text)
organizer.atomic_write_text = full_disk
try:
    errs = organizer.organise_files(organizer.scan_folder(d).plans)
finally:
    organizer.atomic_write_text = real_write
check("#116 the run reports the missing history", any("could not be recorded" in e for e in errs), errs)
check("#116 the file was still moved", (d / "Images" / "new.jpg").exists())

# ---------- #119 Undo leaves a file alone that the run did not move ----------
d = fresh("undo")
(d / "report.pdf").write_text("the original report")
organizer.organise_files(organizer.scan_folder(d).plans)
sorted_file = d / "Documents" / "report.pdf"
sorted_file.unlink()
time.sleep(0.05)
sorted_file.write_text("a different, newer report")
os.utime(sorted_file, (time.time() + 60, time.time() + 60))
errs = organizer.undo_last_run()
check("#119 the different file stays where it is", sorted_file.exists() and not (d / "report.pdf").exists())
check("#119 and Undo says why", any("not the file this run moved" in e for e in errs), errs)

d = fresh("undo_ok")
(d / "a.pdf").write_text("a")
organizer.organise_files(organizer.scan_folder(d).plans)
check("#119 an unchanged file is undone as before", organizer.undo_last_run() == []
      and (d / "a.pdf").exists())
d = fresh("undo_old")
(d / "b.pdf").write_text("b")
organizer.organise_files(organizer.scan_folder(d).plans)
run = organizer._sorted_runs()[-1]
data = json.loads(run.read_text(encoding="utf-8"))
data["moves"] = [{"src": m["src"], "dst": m["dst"]} for m in data["moves"]]   # as v3.6.1 wrote it
run.write_text(json.dumps(data), encoding="utf-8")
check("#119 runs of older versions are undone as before", organizer.undo_last_run() == []
      and (d / "b.pdf").exists())

# ---------- #120 a dangling symlink is a name in use ----------
d = fresh("link")
try:
    os.symlink(str(d / "gone.jpg"), str(d / "a.jpg"))
    have_links = True
except (OSError, NotImplementedError):
    have_links = False
if have_links:
    check("#120 resolve_conflict skips a dangling symlink", utils.resolve_conflict(d / "a.jpg").name == "a_1.jpg")
    (d / "src.jpg").write_text("x")
    try:
        utils.safe_move(d / "src.jpg", d / "a.jpg")
        refused = False
    except FileExistsError:
        refused = True
    check("#120 safe_move never replaces it", refused and os.path.islink(d / "a.jpg"))
else:
    print("SKIP #120 (creating symlinks needs Developer Mode on Windows)")

# ---------- #124 notifications wait for the tray icon ----------
class FakeIcon:
    HAS_NOTIFICATION = True
    def __init__(self, *a, **k):
        self.notes = []; self.setup = None; self.visible = False
    def run(self, setup=None):
        self.setup = setup
    def run_detached(self, setup=None):
        self.setup = setup
    def notify(self, message, title=None):
        self.notes.append(message)
    def update_menu(self): pass
    def stop(self): pass
class FakePystray:
    Icon = FakeIcon
    class Menu:
        SEPARATOR = object()
        def __init__(self, *items): pass
    class MenuItem:
        def __init__(self, *a, **k): pass
real_load, real_mod, real_platform = tray._load, tray.pystray, tray.sys.platform
tray._load = lambda: True
tray.pystray = FakePystray
tray._image = lambda: None
tray.sys.platform = "win32"
try:
    t = tray.TrayIcon("T", lambda: None, lambda: None, lambda: None, lambda: False, lambda: None)
    t.start()
    icon = t._icon
    t.notify("hint")
    check("#124 nothing is sent before the icon is ready", icon.notes == [])
    icon.setup(icon)
    check("#124 the waiting hint is shown when it is ready", icon.notes == ["hint"] and icon.visible)
    t.notify("later")
    check("#124 later notifications go straight out", icon.notes == ["hint", "later"])
    t.stop()
finally:
    tray._load, tray.pystray, tray.sys.platform = real_load, real_mod, real_platform

# ---------- #127 Windows: entry disabled in Task Manager ----------
class FakeWinreg:
    HKEY_CURRENT_USER = "HKCU"; KEY_SET_VALUE = 2; REG_SZ = 1
    store: dict = {}
    class _Key:
        def __init__(self, path): self.path = path
        def __enter__(self): return self
        def __exit__(self, *a): return False
    @classmethod
    def OpenKey(cls, root, path, *a): return cls._Key(path)
    @classmethod
    def CreateKey(cls, root, path): return cls._Key(path)
    @classmethod
    def QueryValueEx(cls, key, name):
        try:
            return cls.store[(key.path, name)], 1
        except KeyError:
            raise FileNotFoundError(2, "not found") from None
    @classmethod
    def SetValueEx(cls, key, name, _r, _t, value): cls.store[(key.path, name)] = value
    @classmethod
    def DeleteValue(cls, key, name):
        if cls.store.pop((key.path, name), None) is None:
            raise FileNotFoundError(2, "not found")
real_winreg, real_plat = autostart._winreg, autostart.sys.platform
autostart._winreg = lambda: FakeWinreg
autostart.sys.platform = "win32"
try:
    autostart.enable()
    check("#127 enabled entry is ticked", autostart.is_enabled())
    FakeWinreg.store[(autostart.APPROVED_KEY, autostart.APP_NAME)] = b"\x03" + bytes(11)
    check("#127 disabled in Task Manager: not ticked", not autostart.is_enabled())
    autostart.refresh()
    check("#127 refresh() does not turn it back on", not autostart.is_enabled())
    autostart.enable()
    check("#127 ticking it again removes the disabled flag", autostart.is_enabled()
          and (autostart.APPROVED_KEY, autostart.APP_NAME) not in FakeWinreg.store)
    FakeWinreg.store[(autostart.APPROVED_KEY, autostart.APP_NAME)] = b"\x02" + bytes(11)
    check("#127 an enabled flag counts as on", autostart.is_enabled())
    autostart.disable()
    check("#127 disable removes both values", not FakeWinreg.store)
finally:
    autostart._winreg, autostart.sys.platform = real_winreg, real_plat

# ---------- #128 Linux Exec line: written and read back ----------
for args in (["/usr/bin/python3", "/home/u/100% done/main.py", "--minimized"],
             ["/opt/a\"b$c`d\\e f/app", "--minimized"],
             ["/usr/bin/simple-organizer", "--minimized"]):
    line = autostart._desktop_exec(args)
    check(f"#128 round trip {args[-2]!r}", autostart._parse_exec(line) == args, line)
check("#128 % is written as %%", "100%% done" in autostart._desktop_exec(["/home/u/100% done/x"]))

shutil.rmtree(APPDATA, ignore_errors=True)
print("\nFAILED:" if fails else "\nALL PASSED", fails)
sys.exit(1 if fails else 0)
