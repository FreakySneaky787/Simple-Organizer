# Simple Organizer

Safe, automatic file organisation for Windows and Linux. Simple Organizer sorts the files in a folder — like **Downloads** or the **Desktop** — into category folders such as `Images`, `Documents` and `Videos`.

Nothing is ever deleted or overwritten, and every run can be undone. No internet, no account, no service running behind your back — the optional tray mode is something you switch on yourself.

**[⬇ Download](https://github.com/FreakySneaky787/Simple-Organizer/releases/latest)** · **[📖 Wiki](https://github.com/FreakySneaky787/Simple-Organizer/wiki)** · **[🐞 Report a bug](https://github.com/FreakySneaky787/Simple-Organizer/issues)**

> **Project status:** Simple Organizer is feature-complete with v3.6.0. Further releases fix bugs only, while I focus on [Simple OS](https://github.com/FreakySneaky787/Simple-OS). Bug reports and pull requests are still very welcome; answers may just take a little longer.

---

## Features

- **Sorts by file type** into Images, Documents, Archives, Videos, Music, Code, Programs, Disk Images and Others — optionally into sub-folders like `Images/Photos` or `Documents/PDFs` → [Categories](https://github.com/FreakySneaky787/Simple-Organizer/wiki/Categories-and-File-Types)
- **Preview first** — a scan only plans; nothing moves until you press Organize. Filter and sort the preview, keep single files with **Don't move**, export it as CSV → [Getting Started](https://github.com/FreakySneaky787/Simple-Organizer/wiki/Getting-Started)
- **Multi-level undo** — undo the last run or any of the last 20 manual and 20 automatic runs, in any order; History shows the folder of every run → [Undo and History](https://github.com/FreakySneaky787/Simple-Organizer/wiki/Undo-and-History)
- **Rules** — your own sorting by extension, name pattern, size or age, with several conditions per rule (e.g. *PDF **and** older than a year*) → [Rules](https://github.com/FreakySneaky787/Simple-Organizer/wiki/Rules)
- **Staging mode** — stage moves, then Commit or Revert → [Staging Mode](https://github.com/FreakySneaky787/Simple-Organizer/wiki/Staging-Mode)
- **Auto-organize** on a schedule — also with the window closed: the app can keep running in the system tray and start at login (Windows and Linux) → [Auto-Organize](https://github.com/FreakySneaky787/Simple-Organizer/wiki/Auto-Organize)
- **Duplicate finder** — byte-identical files, also copies of files you already sorted, moved to the Recycle Bin / Trash on request → [Duplicates](https://github.com/FreakySneaky787/Simple-Organizer/wiki/Duplicates)
- **Recursive scans** with limits on depth, folder count and time; folders left empty are cleaned up (and restored by Undo); a running scan or Organize can be cancelled → [Scanning](https://github.com/FreakySneaky787/Simple-Organizer/wiki/Scanning)
- Light and dark theme, keyboard shortcuts, remembers all settings

## Safe by design

- Files are only **moved** — never deleted, never overwritten (`_1`, `_2` … on name conflicts)
- **System files, shortcuts, temporary files and running downloads** are never moved
- **Online-only cloud files** (OneDrive & co.) are never downloaded
- Drive roots, home and system folders and Git repositories need **confirmation**
- The undo history is written **while** files move, so even a crash leaves an undo record
- Only **one instance** runs at a time; one task at a time
- **Cancel** stops after the current file — what already moved stays undoable

All guarantees: [Safety](https://github.com/FreakySneaky787/Simple-Organizer/wiki/Safety)

---

## Download & Install

### Windows 10 / 11

1. Download `simple_organizer_windows_v3.6.2.zip` from the [latest release](https://github.com/FreakySneaky787/Simple-Organizer/releases/latest)
2. Extract it and double-click `simple_organizer.exe` — no installation needed
3. If SmartScreen warns: right-click → **Properties** → **Unblock** (the exe is not code-signed yet)

The `.sha256` file on the release page is the checksum of the exe:

```powershell
Get-FileHash simple_organizer_windows_v3.6.2\simple_organizer.exe -Algorithm SHA256
```

### Linux

**Debian 12+, Ubuntu, Simple OS:** download `simple-organizer_3.6.2_all.deb` from the [latest release](https://github.com/FreakySneaky787/Simple-Organizer/releases/latest) and install it — it appears in the app menu:

```bash
sudo apt install ./simple-organizer_3.6.2_all.deb
```

**Other distributions** — run it from source (Python 3.10+ with Tkinter):

```bash
sudo dnf install python3-tkinter      # Fedora / Bazzite

git clone https://github.com/FreakySneaky787/Simple-Organizer.git
cd Simple-Organizer
python3 main.py
```

For the tray icon (optional) on Linux: `sudo apt install python3-pystray gir1.2-ayatanaappindicator3-0.1`, or `pip install pystray pillow`. On GNOME the tray needs the *AppIndicator and KStatusNotifierItem Support* extension (preinstalled on Ubuntu). Without a tray, closing the window minimises it instead.

App-menu entry, building a binary and more: [Installation](https://github.com/FreakySneaky787/Simple-Organizer/wiki/Installation) · [Building from Source](https://github.com/FreakySneaky787/Simple-Organizer/wiki/Building-from-Source)

macOS is not supported.

---

## Quick Start

1. **Browse…** to the folder you want to organise
2. **Scan** (`Ctrl+R`) — the Preview tab shows every planned move
3. **Organize** (`Ctrl+O`) — confirm, done
4. Changed your mind? **Undo last** (`Ctrl+Z`)

| Shortcut | Action |
|---|---|
| `Ctrl+R` / `F5` | Scan |
| `Ctrl+O` | Organize |
| `Ctrl+Z` | Undo last run |
| `Ctrl+F` | Filter the preview |
| `Ctrl+1` … `Ctrl+4` | Preview, Duplicates, Log, Rules |
| `Space` / `Delete` | Don't move the selected files (Preview) |
| `Ctrl+Q` | Quit — also when the app keeps running in the tray (a running task stops after the current file) |

Questions? See the [FAQ and Troubleshooting](https://github.com/FreakySneaky787/Simple-Organizer/wiki/FAQ-and-Troubleshooting).

---

## What's New in v3.6.2

Bug-fix release — fixes from a code review of v3.6.1 (#115 – #128):

- **Settings are never lost:** a settings file that is locked for a moment (virus scanner, backup tool) or damaged is no longer replaced by the defaults — a damaged file is kept as `settings_corrupt_<time>.json`, and a locked one is not saved over (#115)
- **History:** if a run cannot be recorded (disk full), you are told, instead of a later Undo undoing the run before it (#116)
- **Undo** leaves a file alone that was replaced or changed after the run, instead of moving it (#119)
- A rule changed during Trash or Commit clears the outdated Preview, so Organize never uses the old rules (#117); Cancel during an automatic scan can no longer be lost (#118)
- **Linux:** a broken symlink in a target folder is no longer replaced (#120); a `%` in the program path no longer breaks the login entry (#128 — thanks to @jay23606 for #129)
- **Background mode:** messages and errors appear again after the window is restored from the taskbar (#121); a warning is no longer replaced by a later success message (#122); the tray's Auto-organize check mark stays right (#123); the one-time tray hint appears on Windows (#124); Quit while the folder picker is open waits for it (#125); Organize now and automatic runs say why they wait for an unorganised Preview (#126)
- **Windows:** Start at login shows the right state after the entry was turned off in Task Manager, and ticking it again turns it back on (#127)

Full notes: [Release v3.6.2](https://github.com/FreakySneaky787/Simple-Organizer/releases/tag/v3.6.2) · Earlier versions: [Changelog](https://github.com/FreakySneaky787/Simple-Organizer/wiki/Changelog) · [All releases](https://github.com/FreakySneaky787/Simple-Organizer/releases)

---

## Where Data Is Stored

Settings, rules, undo history, staging area and `error.log` live in `%APPDATA%\simple_organizer\` on Windows and in `~/.config/simple_organizer/` and `~/.local/share/simple_organizer/` on Linux (XDG directories are honoured). Details: [Data and Settings](https://github.com/FreakySneaky787/Simple-Organizer/wiki/Data-and-Settings)

When reporting a bug, please attach `error.log` if there is one.

---

## Roadmap

Simple Organizer is feature-complete. Ideas that may still come as packaging or maintenance work:

- Flatpak / AppImage packaging for Linux
- Code-signed Windows executable
- Run the test suites on Linux in GitHub Actions

---

## License

MIT License — Copyright (c) 2026 SchnekayOpen. See [LICENSE](LICENSE) for the full text.

### Third-party

Icons are from [Phosphor Icons](https://phosphoricons.com) (MIT License, Copyright (c) 2023 Phosphor Icons). Their path data is bundled in `icons.py`.
