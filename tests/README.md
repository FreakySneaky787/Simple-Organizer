# Tests

Regression tests for every release since v3.4.2 — core suites (`test_v*.py`, no window)
and GUI suites (`test_gui_v*.py`, drive the real app).

```bat
py tests\run_all.py
```

- Only temporary folders are used, also for the app's own settings, rules and history (`sandbox.py`); your files and settings are not touched — on Windows and on Linux.
- Written for **Windows** (Recycle Bin, junctions, read-only attributes, known folders).
- The GUI suites open the app window for a few seconds — don't type while they run.
- One test needs a file system that ignores case. On Windows that is the temp folder; on Linux set `SO_TEST_CASEFOLD_DIR` to a folder on an exFAT or NTFS drive (or on a tmpfs mounted with `casefold`), otherwise that test is skipped.
- GitHub Actions runs them on every push (Python 3.11 and the newest Python).
