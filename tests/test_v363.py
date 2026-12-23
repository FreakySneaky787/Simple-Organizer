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
    return errors, organizer.list_undo_history(limit=1)[0]["file_path"]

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

shutil.rmtree(APPDATA, ignore_errors=True)
print("\nFAILED:" if fails else "\nALL PASSED", fails)
sys.exit(1 if fails else 0)
