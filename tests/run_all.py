"""Run every test script in this folder. Exit code 1 if one of them fails.

    python tests/run_all.py            all suites
    python tests/run_all.py gui_v350   only the suites whose name contains "gui_v350"

The suites use temporary folders only -- also for the app's settings, rules,
history and staging (sandbox.py); nothing on the computer is moved. They are
written for Windows (Recycle Bin, junctions, read-only attributes); the GUI
suites open the app window for a moment.
"""
import os
import shutil
import site
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def child_env(sandbox: Path, environ: dict[str, str] | None = None) -> dict[str, str]:
    """The environment a suite is started with.

    On Linux the home folder and the XDG folders point into sandbox, so even a
    suite that forgets sandbox.isolate() cannot reach the real settings, rules
    and history. Packages installed with "pip install --user" (pystray) live
    in the home folder too and stay available through PYTHONUSERBASE.
    """
    # The long form of the temp folder: CI machines use an 8.3 short name
    # (C:\Users\RUNNER~1\...), which the app resolves to the long one.
    temp = str(Path(tempfile.gettempdir()).resolve())
    env = {**(os.environ if environ is None else environ),
           "PYTHONIOENCODING": "utf-8", "TEMP": temp, "TMP": temp}
    if sys.platform != "win32":
        home = sandbox / "home"
        home.mkdir(parents=True, exist_ok=True)
        env.setdefault("PYTHONUSERBASE", site.getuserbase())
        env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"),
                   XDG_DATA_HOME=str(home / ".local" / "share"))
    return env


def main() -> int:
    wanted = sys.argv[1:]
    scripts = [s for s in sorted(HERE.glob("test_*.py"))
               if not wanted or any(w in s.stem for w in wanted)]
    sandbox = Path(tempfile.mkdtemp(prefix="so_run_all_"))
    env = child_env(sandbox)
    failed: list[str] = []
    for script in scripts:
        start = time.monotonic()
        run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", env=env, cwd=HERE.parent)
        ok = run.returncode == 0 and "ALL PASSED" in run.stdout
        print(f"{'ok  ' if ok else 'FAIL'}  {script.name:<22} {time.monotonic() - start:5.1f}s", flush=True)
        if not ok:
            failed.append(script.name)
            print("\n".join(line for line in run.stdout.splitlines() if not line.startswith("PASS ")))
            print(run.stderr[-4000:])
    shutil.rmtree(sandbox, ignore_errors=True)
    print(f"\n{len(scripts) - len(failed)} of {len(scripts)} suites passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
