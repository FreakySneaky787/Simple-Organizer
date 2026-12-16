"""Regression test for #128: a % or a backslash in the program path must be escaped in the Linux Exec line."""
import sys
from pathlib import Path

ROOT = str(Path(__file__).resolve().parents[1])   # the repository folder
sys.path.insert(0, ROOT)

fails: list[str] = []
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)

import autostart

got = autostart._desktop_exec(["/home/u/100% done\\x/main.py", "--minimized"])
want = r'"/home/u/100%% done\\\\x/main.py" --minimized'
check("#128 Exec escapes % and backslashes", got == want, f"expected {want!r}, got {got!r}")

print("\nFAILED:" if fails else "\nALL PASSED", fails)
sys.exit(1 if fails else 0)
