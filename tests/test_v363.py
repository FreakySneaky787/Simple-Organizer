"""Core tests for the fixes from the code review of v3.6.2: Undo of a folder
that is not reachable, of a file deleted since and after a clock change, and
of a file named like a folder that got sub-folders."""
import json, os, shutil, sys, tempfile, time
from pathlib import Path

APPDATA = Path(tempfile.mkdtemp(prefix="so363_"))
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

import organizer, rules
from rules import Rule

def fresh(*parts):
    d = APPDATA.joinpath("w", *parts)
    d.mkdir(parents=True)
    return d.resolve()

def organise(d, **scan_options):
    errors = organizer.organise_files(organizer.scan_folder(d, **scan_options).plans,
                                      remove_empty_dirs=True)
    newest = organizer.list_undo_history(limit=1)   # empty if nothing ever moved
    return errors, (newest[0]["file_path"] if newest else None)

def moves_left(run):
    return len(json.loads(run.read_text(encoding="utf-8"))["moves"]) if run.exists() else 0

# ---------- Undo while the organised folder is not reachable ----------
d = fresh("unplugged")
(d / "a.pdf").write_text("a")
(d / "b.jpg").write_text("b")
_, run = organise(d)
away = d.with_name("unplugged_away")
d.rename(away)   # like an unplugged drive: nothing is at the old path
errs = organizer.undo_specific_run(run)
check("unreachable folder: Undo reports both files", len(errs) == 2, errs)
check("unreachable folder: the run stays in the history", run.exists() and moves_left(run) == 2)
check("unreachable folder: nothing is created at the old place", not d.exists())
shutil.rmtree(d, ignore_errors=True)
away.rename(d)   # plugged in again
errs = organizer.undo_specific_run(run)
check("reachable again: the same run can be undone", errs == [] and not run.exists()
      and sorted(os.listdir(d)) == ["a.pdf", "b.jpg"], (errs, os.listdir(d)))

d = fresh("unplugged_sub")
(d / "sub").mkdir()
(d / "sub" / "c.pdf").write_text("c")
_, run = organise(d, recursive=True)
check("(setup) the emptied sub-folder was removed", not (d / "sub").exists())
away = d.with_name("unplugged_sub_away")
d.rename(away)
errs = organizer.undo_specific_run(run)
check("unreachable folder: emptied sub-folders are not created at the old place", not d.exists())
check("unreachable folder: that run stays in the history too", bool(errs) and run.exists()
      and moves_left(run) == 1, errs)
shutil.rmtree(d, ignore_errors=True)
away.rename(d)
errs = organizer.undo_specific_run(run)
check("reachable again: the file is back in its sub-folder", errs == []
      and (d / "sub" / "c.pdf").exists(), errs)

# ---------- Undo when a sorted file was deleted since: unchanged, it is skipped ----------
d = fresh("deleted")
(d / "keep.pdf").write_text("k")
(d / "lost.jpg").write_text("l")
_, run = organise(d)
(d / "Images" / "lost.jpg").unlink()
errs = organizer.undo_specific_run(run)
check("deleted file: the other file is restored", errs == [] and (d / "keep.pdf").exists(), errs)
check("deleted file: nothing is left to undo, the run leaves the history", not run.exists())

# ---------- Undo after the clocks changed (FAT stores local time) ----------
for label, shift in (("one hour later", 3600), ("one hour earlier", -3600)):
    d = fresh("clock" + str(shift))
    (d / "old.pdf").write_text("x")
    _, run = organise(d)
    sorted_file = d / "Documents" / "old.pdf"
    st = sorted_file.stat()
    os.utime(sorted_file, (st.st_atime, st.st_mtime + shift))
    errs = organizer.undo_specific_run(run)
    check(f"clock change: a file dated exactly {label} is still undone",
          errs == [] and (d / "old.pdf").exists(), errs)
d = fresh("half_hour")
(d / "new.pdf").write_text("x")
_, run = organise(d)
sorted_file = d / "Documents" / "new.pdf"
st = sorted_file.stat()
os.utime(sorted_file, (st.st_atime, st.st_mtime + 1800))
errs = organizer.undo_specific_run(run)
check("clock change: a file changed half an hour later is still left alone (#119)",
      len(errs) == 1 and sorted_file.exists(), errs)

# ---------- Undo of a file named like a folder that got sub-folders ----------
d = fresh("like_folder")
(d / "Music").write_text("a file without an extension")
(d / "song.mp3").write_text("s")
errs, run = organise(d, use_subcategories=True)
check("(setup) the file went to Others, the song to Music/MP3", errs == []
      and (d / "Others" / "Music").is_file() and (d / "Music" / "MP3" / "song.mp3").is_file(), errs)
errs = organizer.undo_specific_run(run)
check("file named like a category with sub-folders: back under its own name",
      (d / "Music").is_file() and sorted(os.listdir(d)) == ["Music", "song.mp3"], sorted(os.listdir(d)))
check("file named like a category with sub-folders: no error", errs == [], errs)

rules.save_rules([Rule("x", True, "extension", "xyz", "Others/X")])
d = fresh("like_rule_folder")
(d / "Others").write_text("a file named like the category it goes to")
(d / "a.xyz").write_text("x")
errs, run = organise(d)
check("(setup) both files are in Others", errs == [] and (d / "Others" / "Others").is_file()
      and (d / "Others" / "X" / "a.xyz").is_file(), errs)
errs = organizer.undo_specific_run(run)
check("file named like its own folder next to a rule folder: back under its own name",
      (d / "Others").is_file() and sorted(os.listdir(d)) == ["Others", "a.xyz"], sorted(os.listdir(d)))
rules.save_rules([])

# ---------- staging: a manifest that cannot be read is never replaced ----------
manifest = organizer.STAGING_MANIFEST_FILE

def staged():
    data = json.loads(manifest.read_text(encoding="utf-8"))
    return sorted(Path(e["src"]).name for e in data["entries"])

def stage(d):
    logs: list[str] = []
    errors = organizer.organise_files(organizer.scan_folder(d).plans, staging=True,
                                      log_callback=logs.append)
    return errors, logs

class locked:
    """The manifest is held by a virus scanner or backup tool: its first
    `reads` reads fail, and so does moving it away while `moves` is set."""
    def __init__(self, reads=0, moves=False):
        self.reads, self.moves = reads, moves
    def __enter__(self):
        self.real = Path.read_bytes, Path.read_text, Path.replace
        def read(real):
            def method(path, *args, **kwargs):
                if path == manifest and self.reads > 0:
                    self.reads -= 1
                    raise PermissionError(13, "The process cannot access the file")
                return real(path, *args, **kwargs)
            return method
        def replace(path, target):
            if path == manifest and self.moves:
                raise PermissionError(13, "The process cannot access the file")
            return self.real[2](path, target)
        Path.read_bytes, Path.read_text, Path.replace = read(self.real[0]), read(self.real[1]), replace
    def __exit__(self, *exc):
        Path.read_bytes, Path.read_text, Path.replace = self.real

def backups():
    return sorted(manifest.parent.glob("staging_manifest_corrupt_*.json"))

d = fresh("stage_locked")
(d / "first.pdf").write_text("1")
errs, _ = stage(d)
check("(setup) the first file is staged", errs == [] and staged() == ["first.pdf"], errs)
(d / "second.jpg").write_text("2")
with locked(reads=99, moves=True):
    errs, logs = stage(d)
check("locked manifest: the staging run reports it", len(errs) == 1 and "manifest" in errs[0], errs)
check("locked manifest: nothing is staged", (d / "second.jpg").exists(), os.listdir(d))
check("locked manifest: the file staged before keeps its entry", staged() == ["first.pdf"], staged())
check("locked manifest: no backup is claimed", not backups()
      and not any("corrupt" in line for line in logs), logs)
with locked(reads=2, moves=True):
    errs, _ = stage(d)
check("manifest locked for a moment: the run waits and goes on",
      errs == [] and staged() == ["first.pdf", "second.jpg"], (errs, staged()))
errs = organizer.revert_staging()
check("both staged files can be reverted", errs == [] and not manifest.exists()
      and sorted(os.listdir(d)) == ["first.pdf", "second.jpg"], (errs, os.listdir(d)))

d = fresh("stage_damaged")
(d / "third.pdf").write_text("3")
manifest.write_text("{ broken", encoding="utf-8")
with locked(moves=True):
    errs, logs = stage(d)
check("damaged manifest that cannot be moved aside: nothing is staged",
      len(errs) == 1 and (d / "third.pdf").exists(), (errs, os.listdir(d)))
check("damaged manifest that cannot be moved aside: it is not replaced",
      manifest.read_text(encoding="utf-8") == "{ broken")
errs, logs = stage(d)
check("damaged manifest: kept as a backup, the run goes on", errs == [] and staged() == ["third.pdf"]
      and [b.read_text(encoding="utf-8") for b in backups()] == ["{ broken"], (errs, backups()))
check("damaged manifest: the log names the backup", any(b.name in line for b in backups() for line in logs), logs)
organizer.revert_staging()

# ---------- rules.json that is damaged or has an invalid entry ----------
rules_file = rules.RULES_FILE
rules_file.parent.mkdir(parents=True, exist_ok=True)
RULE = {"name": "Invoices", "enabled": True, "condition_type": "name_pattern",
        "condition_value": "invoice*", "target_folder": "Invoices"}

def rule_backups():
    return sorted(rules_file.parent.glob("rules_corrupt_*.json"))

d = fresh("rules_damaged")
(d / "invoice_2026.pdf").write_text("x")
damaged = json.dumps([RULE])[:-1] + ",]"   # a trailing comma left by a hand edit
rules_file.write_text(damaged, encoding="utf-8")
res = organizer.scan_folder(d)
check("damaged rules: nothing is planned without the rules", res.plans == [],
      [p.category for p in res.plans])
check("damaged rules: the file is kept as a backup",
      [b.read_text(encoding="utf-8") for b in rule_backups()] == [damaged], rule_backups())
check("damaged rules: the scan names the backup",
      any(b.name in e for b in rule_backups() for e in res.errors), res.errors)
check("damaged rules: the app is told to warn the user",
      any(b.name in getattr(res, "rules_problem", "") for b in rule_backups()))
rules_file.write_text(json.dumps([RULE]), encoding="utf-8")   # repaired
res = organizer.scan_folder(d)
check("repaired rules: the file goes to the rule folder",
      [p.category for p in res.plans] == ["Invoices"] and not getattr(res, "rules_problem", "x"),
      [p.category for p in res.plans])

rules_file.write_text('{"not": "a list"}', encoding="utf-8")
try:
    answer = rules.load_rules()
except rules.RulesReadError as exc:
    answer = exc
check("damaged rules: load_rules never answers 'no rules'", isinstance(answer, rules.RulesReadError), answer)
check("damaged rules: once it is moved aside there are no rules", rules.load_rules() == [])
for b in rule_backups():
    b.unlink()

typo = {k: v for k, v in RULE.items() if k != "enabled"} | {"name": "Typo", "enable": True}
rules_file.write_text(json.dumps([RULE, typo, "not a rule"]), encoding="utf-8")
problems: list[str] = []
try:
    loaded = rules.load_rules(problems)
except TypeError:   # before the fix: no way to learn about skipped entries
    loaded = rules.load_rules()
check("invalid entries: the valid rule still loads", [r.name for r in loaded] == ["Invoices"])
check("invalid entries: both are reported", len(problems) == 1 and "2" in problems[0], problems)
res = organizer.scan_folder(d)
check("invalid entries: the scan goes on and warns", [p.category for p in res.plans] == ["Invoices"]
      and any("rules.json" in e for e in res.errors), res.errors)
check("invalid entries: reading makes no copy", rule_backups() == [])
rules.save_rules(loaded)   # what the Rules tab does after every change
check("invalid entries: saving keeps a copy that still has them",
      len(rule_backups()) == 1 and typo in json.loads(rule_backups()[0].read_text(encoding="utf-8")),
      rule_backups())
rules.save_rules(loaded)
check("valid rules: saving makes no further copy", len(rule_backups()) == 1, rule_backups())
check("valid rules: nothing to report", rules.load_rules(problems := []) is not None and problems == [], problems)
for b in rule_backups():
    b.unlink()
rules.save_rules([])

# ---------- folders whose names differ only in case, on a file system that ignores case ----------
def folder_ignoring_case():
    """A fresh folder on a file system that ignores case: the temp folder on
    Windows and macOS; on Linux a folder given in SO_TEST_CASEFOLD_DIR (an
    exFAT or NTFS drive, or a tmpfs mounted with casefold). None without one."""
    for place in (os.environ.get("SO_TEST_CASEFOLD_DIR"), str(APPDATA)):
        if not place:
            continue
        folder = Path(place) / "so363_Case"
        try:
            shutil.rmtree(folder, ignore_errors=True)
            folder.mkdir(parents=True)
            if (Path(place) / "SO363_CASE").is_dir():
                return folder.resolve()
            folder.rmdir()
        except OSError:
            continue
    return None

def files_in(folder):
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())

case_dir = folder_ignoring_case()
if case_dir is None:
    print("SKIP folders that differ only in case (no file system that ignores case; "
          "set SO_TEST_CASEFOLD_DIR to a folder on one)")
else:
    d = case_dir / "category"
    (d / "MUSIC" / "Artist").mkdir(parents=True)
    (d / "MUSIC" / "song.mp3").write_text("s")
    (d / "MUSIC" / "Artist" / "track.mp3").write_text("t")
    (d / "new.mp3").write_text("n")
    for _ in range(2):   # what Auto-organize does at every interval
        organise(d, recursive=True)
    check("MUSIC is the Music folder: its files keep their names and sub-folders",
          files_in(d) == ["MUSIC/Artist/track.mp3", "MUSIC/new.mp3", "MUSIC/song.mp3"], files_in(d))

    rules.save_rules([Rule("bills", True, "name_pattern", "bill*", "Invoices")])
    d = case_dir / "rule"
    (d / "INVOICES" / "2025").mkdir(parents=True)
    (d / "INVOICES" / "2025" / "bill.pdf").write_text("b")
    (d / "INVOICES" / "bill_old.pdf").write_text("o")
    for _ in range(2):
        organise(d, recursive=True)
    check("INVOICES is the rule folder Invoices: its files stay as they are",
          files_in(d) == ["INVOICES/2025/bill.pdf", "INVOICES/bill_old.pdf"], files_in(d))

    # Not only A-Z: such a file system also reads "STRASSE" as "Straße".
    rules.save_rules([Rule("street", True, "name_pattern", "plan*", "Straße")])
    d = case_dir / "sharp_s"
    (d / "STRASSE" / "2025").mkdir(parents=True)
    (d / "STRASSE" / "2025" / "plan.pdf").write_text("p")
    if (d / "Straße").is_dir():
        for _ in range(2):
            organise(d, recursive=True)
        check("STRASSE is the rule folder Straße: its files stay as they are",
              files_in(d) == ["STRASSE/2025/plan.pdf"], files_in(d))
    else:
        print("SKIP STRASSE / Straße (this file system tells them apart)")
    rules.save_rules([])
    shutil.rmtree(case_dir, ignore_errors=True)

# ---------- a target folder that is a link to the folder the file is in ----------
d = fresh("link_to_own_folder")
(d / "Photos").mkdir()
(d / "Photos" / "a.jpg").write_text("a")
try:
    os.symlink(str(d / "Photos"), str(d / "Images"), target_is_directory=True)
    have_links = True
except (OSError, NotImplementedError):
    have_links = False
if have_links:
    for _ in range(2):
        organise(d, recursive=True)
    check("Images links to the file's own folder: the file keeps its name",
          files_in(d / "Photos") == ["a.jpg"], files_in(d / "Photos"))
else:
    print("SKIP link to the file's own folder (creating symlinks needs Developer Mode on Windows)")

# ---------- a recursive scan never enters the program folders of the home folder ----------
users = fresh("users")
home = users / "me"
for sub in (".config/app", ".ssh", ".mozilla/firefox", "Projects/.notes", "Downloads"):
    (home / sub).mkdir(parents=True)
(home / ".config" / "app" / "settings.json").write_text("{}")
(home / ".ssh" / "id_rsa").write_text("key")
(home / ".mozilla" / "firefox" / "places.sqlite").write_text("db")
(home / "Projects" / ".notes" / "note.txt").write_text("the user's own hidden folder")
(home / "Downloads" / ".hidden.pdf").write_text("h")
(home / "Downloads" / "a.pdf").write_text("a")
real_home = Path.home
Path.home = classmethod(lambda cls: home)   # never the real home folder
try:
    res = organizer.scan_folder(home, recursive=True, include_hidden=True)
    from_above = organizer.scan_folder(users, recursive=True, include_hidden=True)
finally:
    Path.home = real_home
planned = sorted(p.source.relative_to(home).as_posix() for p in res.plans)
check("home folder with hidden files: nothing in .config, .ssh or .mozilla is planned",
      not any(n.startswith(".") for n in planned), planned)
check("home folder with hidden files: the user's own hidden files and folders are",
      planned == ["Downloads/.hidden.pdf", "Downloads/a.pdf", "Projects/.notes/note.txt"], planned)
check("home folder with hidden files: the scan says what it left alone",
      any(".ssh" in n for n in res.notes), res.notes)
check("scan from the folder above: the program folders are left alone too",
      sorted(p.source.relative_to(users).as_posix() for p in from_above.plans)
      == ["me/Downloads/.hidden.pdf", "me/Downloads/a.pdf", "me/Projects/.notes/note.txt"],
      [p.source.relative_to(users).as_posix() for p in from_above.plans])

# ---------- nor does a scan move the hidden files directly in the home folder ----------
users = fresh("users_dotfiles")
home = users / "me"
(home / "Downloads").mkdir(parents=True)
for name in (".bashrc", ".gitconfig", "notes.txt", "Downloads/.hidden.pdf"):
    (home / name).write_text("x")

def planned_in(folder, **options):
    result = organizer.scan_folder(folder, include_hidden=True, **options)
    return sorted(p.source.relative_to(folder).as_posix() for p in result.plans), result.notes

Path.home = classmethod(lambda cls: home)   # never the real home folder
try:
    top, top_notes = planned_in(home)
    deep, deep_notes = planned_in(home, recursive=True)
    above, _ = planned_in(users, recursive=True)
    inside, _ = planned_in(home / "Downloads")
finally:
    Path.home = real_home
check("home folder with hidden files: .bashrc and .gitconfig are not planned", top == ["notes.txt"], top)
check("... nor with Scan subdirectories; hidden files in its folders still are",
      deep == ["Downloads/.hidden.pdf", "notes.txt"], deep)
check("... nor in a scan from the folder above",
      above == ["me/Downloads/.hidden.pdf", "me/notes.txt"], above)
check("a folder inside the home folder: its hidden files are planned as before",
      inside == [".hidden.pdf"], inside)
check("home folder with hidden files: the scan names the files it left alone",
      any(".bashrc" in n for n in top_notes) and any(".bashrc" in n for n in deep_notes),
      (top_notes, deep_notes))

# ---------- automatic runs leave a file alone that was changed a moment ago ----------
def names(plans):
    return sorted(p.source.name for p in plans)

d = fresh("still_written")
(d / "big.iso").write_text("half of a download, under its final name")
(d / "old.pdf").write_text("finished long ago")
long_ago = time.time() - 3600
os.utime(d / "old.pdf", (long_ago, long_ago))
try:
    res = organizer.scan_folder(d, quiet_seconds=organizer.QUIET_SECONDS)   # an automatic run
    check("automatic scan: a file changed a moment ago is not planned",
          names(res.plans) == ["old.pdf"], names(res.plans))
    check("automatic scan: the scan says that it left a file alone", len(res.notes) == 1, res.notes)
except (TypeError, AttributeError) as exc:
    check("automatic scan: a file changed a moment ago is not planned", False, exc)
check("manual scan: the file is planned as before", names(organizer.scan_folder(d).plans)
      == ["big.iso", "old.pdf"])

os.utime(d / "big.iso", (long_ago, long_ago))
plans = organizer.scan_folder(d).plans                    # quiet at the time of the scan ...
(d / "big.iso").write_text("the download goes on")       # ... and written again before its move
errs = organizer.organise_files(plans, scheduled=True, quiet_seconds=organizer.QUIET_SECONDS)
check("automatic Organize: a file written again since the scan stays where it is",
      errs == [] and (d / "big.iso").exists() and (d / "Documents" / "old.pdf").exists(),
      (errs, files_in(d)))
errs = organizer.organise_files(organizer.scan_folder(d).plans)
check("manual Organize: the file is moved as before", errs == []
      and (d / "Disk Images" / "big.iso").exists(), (errs, files_in(d)))

shutil.rmtree(APPDATA, ignore_errors=True)
print("\nFAILED:" if fails else "\nALL PASSED", fails)
sys.exit(1 if fails else 0)
