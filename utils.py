"""
utils.py — Shared constants, category mappings, and helper utilities.
"""

import errno
import os
import shutil
import stat
import sys
import time
from pathlib import Path

# ---------------------------------------------------------------------------
# File category → extension mapping
# ---------------------------------------------------------------------------

CATEGORY_MAP: dict[str, list[str]] = {
    "Images":      ["jpg", "jpeg", "png", "gif", "webp", "bmp", "tiff", "tif",
                    "heic", "heif", "avif", "jxl",
                    "svg", "ico", "psd", "xcf", "kra", "raw", "cr2", "nef", "arw", "dng"],
    "Documents":   ["pdf", "docx", "docm", "doc", "txt", "odt", "rtf", "xlsx", "xlsm", "xls",
                    "ods", "pptx", "pptm", "ppt", "odp", "pps", "ppsx", "csv", "md",
                    "epub", "mobi", "eml", "msg"],
    "Archives":    ["zip", "tar", "gz", "rar", "7z", "bz2", "xz", "tgz"],
    "Videos":      ["mp4", "mkv", "mov", "avi", "wmv", "flv", "webm", "m4v", "mpeg", "mpg",
                    "m2ts", "mts"],
    "Music":       ["mp3", "wav", "flac", "aac", "ogg", "wma", "m4a", "opus", "aiff"],
    "Code":        ["py", "ipynb", "js", "ts", "jsx", "tsx", "html", "htm", "css",
                    "cpp", "c", "h", "java", "rb", "go", "rs", "php", "sh", "bash",
                    "json", "yaml", "yml", "toml", "xml", "sql", "r", "swift", "kt", "dart"],
    "Programs":    ["exe", "msi", "dmg", "pkg", "apk", "appimage", "deb", "rpm", "flatpakref"],
    "Disk Images": ["iso", "img"],
    "Others":      [],  # catch-all — any extension not matched above
}

# Build reverse lookup: extension → category
EXT_TO_CATEGORY: dict[str, str] = {}
for _category, _extensions in CATEGORY_MAP.items():
    if _category == "Others":
        continue
    for _ext in _extensions:
        EXT_TO_CATEGORY[_ext.lower()] = _category


# ---------------------------------------------------------------------------
# Sub-category mapping  (category → extension → sub-folder name)
# Applies only when the user enables "Use sub-categories" in the UI.
# ---------------------------------------------------------------------------

SUBCATEGORY_MAP: dict[str, dict[str, str]] = {
    "Images": {
        # Standard photos / raster
        "jpg":  "Photos", "jpeg": "Photos", "png":  "Photos",
        "webp": "Photos", "bmp":  "Photos", "tiff": "Photos", "tif": "Photos",
        "heic": "Photos", "heif": "Photos", "avif": "Photos", "jxl": "Photos",
        # Animated
        "gif":  "GIFs",
        # Vector
        "svg":  "Vector",
        # Icons
        "ico":  "Icons",
        # Editing / layered (Photoshop, GIMP, Krita, Paint.NET)
        "psd":  "Editing", "xcf": "Editing", "kra": "Editing",
        # Camera raw formats
        "raw":  "Raw", "cr2": "Raw", "nef": "Raw", "arw": "Raw", "dng": "Raw",
    },
    "Documents": {
        "pdf":  "PDFs",
        # Word processing
        "docx": "Word",  "docm": "Word",  "doc": "Word",  "odt": "Word",  "rtf": "Word",
        # Spreadsheets
        "xlsx": "Spreadsheets", "xlsm": "Spreadsheets", "xls": "Spreadsheets",
        "ods":  "Spreadsheets", "csv": "Spreadsheets",
        # Presentations
        "pptx": "Presentations", "pptm": "Presentations", "ppt":  "Presentations",
        "odp":  "Presentations", "pps":  "Presentations", "ppsx": "Presentations",
        # Plain text
        "txt":  "Text", "md": "Text",
        # E-books and e-mails
        "epub": "Ebooks", "mobi": "Ebooks",
        "eml":  "Email",  "msg":  "Email",
    },
    "Archives": {
        "zip": "ZIP",
        "rar": "RAR",
        "7z":  "7Zip",
        "tar": "TAR", "gz": "TAR", "tgz": "TAR", "bz2": "TAR", "xz": "TAR",
    },
    "Videos": {
        "mp4":  "MP4",  "m4v":  "MP4",
        "mkv":  "MKV",
        "avi":  "AVI",
        "mov":  "MOV",
        "wmv":  "WMV",
        "webm": "WebM",
        "flv":  "FLV",
        "mpeg": "MPEG", "mpg": "MPEG",
        # Transport streams: TV/screen recordings, camcorders, Blu-ray
        "ts":   "TS",   "m2ts": "TS",  "mts": "TS",
    },
    "Music": {
        # Lossless
        "flac": "Lossless", "wav": "Lossless", "aiff": "Lossless",
        # Lossy
        "mp3":  "MP3",
        "aac":  "AAC",  "m4a":  "AAC",
        "ogg":  "OGG",  "opus": "OGG",
        "wma":  "WMA",
    },
    "Code": {
        "py": "Python", "ipynb": "Python",
        "js": "JavaScript", "ts": "JavaScript",
        "jsx": "JavaScript", "tsx": "JavaScript",
        "html": "Web", "htm": "Web", "css": "Web",
        "java": "Java", "kt": "Java",
        "cpp": "C_CPP", "c": "C_CPP", "h": "C_CPP",
        "go":    "Go",
        "rs":    "Rust",
        "rb":    "Ruby",
        "php":   "PHP",
        "swift": "Swift",
        "dart":  "Dart",
        "sh": "Shell", "bash": "Shell",
        "json": "Config", "yaml": "Config", "yml": "Config",
        "toml": "Config", "xml": "Config",
        "sql":   "SQL",
        "r":     "R",
    },
    "Programs": {
        "exe": "Windows", "msi": "Windows",
        "dmg": "macOS",   "pkg": "macOS",
        "apk": "Android",
        "appimage": "Linux", "deb": "Linux", "rpm": "Linux", "flatpakref": "Linux",
    },
}


# Windows attributes of files whose content is not on the disk: OneDrive /
# Dropbox / iCloud "online-only" placeholders and offline storage. Reading such
# a file downloads (recalls) it, and so does moving it out of the sync folder.
_FILE_ATTRIBUTE_OFFLINE               = 0x0000_1000
_FILE_ATTRIBUTE_RECALL_ON_OPEN        = 0x0004_0000
_FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS = 0x0040_0000
_NOT_LOCAL_ATTRIBUTES = (_FILE_ATTRIBUTE_OFFLINE | _FILE_ATTRIBUTE_RECALL_ON_OPEN
                         | _FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS)


def is_cloud_placeholder(st: os.stat_result) -> bool:
    """True if the file's content is only in the cloud (or offline storage).

    st_file_attributes only exists on Windows; elsewhere this is always False.
    """
    return bool(getattr(st, "st_file_attributes", 0) & _NOT_LOCAL_ATTRIBUTES)


_TS_PACKET = 188          # MPEG transport stream packet size
_TS_SYNC   = 0x47         # every packet starts with this byte
_TS_ONLINE_ONLY_VIDEO_SIZE = 1024 * 1024


def is_mpeg_ts(file_path: Path) -> bool:
    """True if a .ts file is an MPEG transport stream video, not TypeScript.

    A transport stream repeats the sync byte 0x47 every 188 bytes; checking
    three packets rules out text files that happen to start with "G". Online-
    only cloud files are not read (that would download them): there the size
    decides, since source files are small and videos are large.
    """
    try:
        st = file_path.stat()
        if is_cloud_placeholder(st):
            return st.st_size >= _TS_ONLINE_ONLY_VIDEO_SIZE
        with file_path.open("rb") as fh:
            head = fh.read(2 * _TS_PACKET + 1)
    except OSError:
        return False
    return len(head) == 2 * _TS_PACKET + 1 and all(
        head[i] == _TS_SYNC for i in (0, _TS_PACKET, 2 * _TS_PACKET))


def get_category(file_path: Path) -> str:
    """Return the top-level target category name for a given file path."""
    suffix = file_path.suffix.lstrip(".").lower()
    if not suffix:
        return "Others"
    if suffix == "ts" and is_mpeg_ts(file_path):
        return "Videos"
    return EXT_TO_CATEGORY.get(suffix, "Others")


def get_subcategory(file_path: Path, category: str) -> str:
    """Return the sub-folder name within category, or '' if none defined."""
    suffix = file_path.suffix.lstrip(".").lower()
    return SUBCATEGORY_MAP.get(category, {}).get(suffix, "")


# Default directory names excluded from recursive scanning at all depths.
# /proc and /sys are excluded by absolute path in the scanner, not by name,
# so user folders that happen to be called "proc" or "sys" are still scanned.
DEFAULT_EXCLUDED_DIRS: frozenset[str] = frozenset({
    ".cache", ".local", ".git", "node_modules",
})

# Files that are never moved: OS metadata that breaks folder views when moved.
ALWAYS_SKIPPED_FILES: frozenset[str] = frozenset({
    "desktop.ini", "thumbs.db", "ehthumbs.db", ".ds_store", ".directory",
})

# Downloads that are still running and temporary files that a program has open.
IN_PROGRESS_SUFFIXES: frozenset[str] = frozenset({
    ".crdownload", ".part", ".partial", ".download", ".opdownload",
    ".tmp", ".temp", ".!ut", ".!qb",
})

# The part of IN_PROGRESS_SUFFIXES that browsers and download tools append to
# the final file name ("setup.zip.part"). Firefox also creates an empty file
# with the final name while the download runs.
DOWNLOAD_SUFFIXES: frozenset[str] = frozenset({
    ".crdownload", ".part", ".partial", ".download", ".opdownload", ".!ut", ".!qb",
})

# Shortcuts and launchers: moving them empties the Desktop / Start menu.
SHORTCUT_SUFFIXES: frozenset[str] = frozenset({
    ".lnk", ".url", ".desktop", ".webloc",
})


def is_transient_file(name: str) -> bool:
    """Return True for files that must be left alone: OS metadata, shortcuts,
    downloads still in progress, temp files and the lock files of Microsoft
    Office (~$Report.docx) and LibreOffice (.~lock.Report.odt#)."""
    lower = name.lower()
    if lower in ALWAYS_SKIPPED_FILES or lower.startswith("~$"):
        return True
    if lower.startswith(".~lock.") and lower.endswith("#"):
        return True
    suffix = Path(lower).suffix
    return suffix in IN_PROGRESS_SUFFIXES or suffix in SHORTCUT_SUFFIXES


def download_target(path: str) -> str | None:
    """For a running download (".../setup.zip.part") return the path of the
    file it will become (".../setup.zip"), else None."""
    suffix = os.path.splitext(path)[1].lower()
    return path[:-len(suffix)] if suffix in DOWNLOAD_SUFFIXES else None


def _is_cross_device(exc: OSError, src: Path, dst: Path) -> bool:
    if exc.errno == errno.EXDEV:   # also what Windows' ERROR_NOT_SAME_DEVICE maps to
        return True
    try:
        return src.stat().st_dev != dst.parent.stat().st_dev
    except OSError:
        return False


def _unlink(path: Path | str) -> None:
    """os.unlink that also removes files with the Windows read-only attribute.

    A rename moves such files without complaint, so a move across drives must
    delete them too. If the delete still fails, the attribute is restored.
    """
    try:
        os.unlink(path)
        return
    except PermissionError:
        if sys.platform != "win32":
            raise
        mode = os.stat(path).st_mode
        if mode & stat.S_IWRITE:
            raise   # not read-only: the file is locked by another program
    os.chmod(path, mode | stat.S_IWRITE)
    try:
        os.unlink(path)
    except OSError:
        try:
            os.chmod(path, mode)
        except OSError:
            pass
        raise


def safe_move(src: Path, dst: Path) -> None:
    """Move the file src to dst, which must not exist yet.

    Never leaves two copies behind: on the same drive this is a rename. Across
    drives the file is copied (refusing to overwrite an existing dst), then
    the original is deleted -- and if that delete fails (e.g. the file is open
    in another program) the copy is removed again and the error is raised.
    shutil.move would leave the copy behind, untracked by history or staging.
    Timestamps and attributes are copied on a best-effort basis: drives that
    cannot store them (FAT, exFAT, network shares) do not make the move fail.
    """
    # os.rename replaces an existing file on Linux/macOS; lexists also sees a
    # dangling symlink, which exists() reports as missing (#120).
    if os.path.lexists(dst):
        raise FileExistsError(errno.EEXIST, "The destination already exists", str(dst))
    try:
        os.rename(src, dst)
        return
    except OSError as exc:
        if not _is_cross_device(exc, src, dst):
            raise
    created = False
    try:
        with open(src, "rb") as fin:
            with open(dst, "xb") as fout:   # "x": never overwrite an existing file
                created = True
                shutil.copyfileobj(fin, fout, 1024 * 1024)
        try:
            shutil.copystat(src, dst)
        except OSError:
            pass
        _unlink(src)
    except BaseException:
        if created:   # only ever remove the copy this call made
            try:
                _unlink(dst)
            except OSError:
                pass
        raise


def _fsync_dir(directory: Path) -> None:
    """Flush a directory entry (a rename) to disk. Not possible on Windows."""
    if os.name == "nt":
        return
    try:
        fd = os.open(directory, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def atomic_write_text(path: Path, text: str, retries: int = 5) -> None:
    """Write text so readers see either the old or the new file, never half of it.

    Retries the final rename briefly: on Windows a virus scanner or sync client
    can hold the target open for a moment. The data is flushed to disk before
    the rename, and the directory after it, so a power cut cannot leave an
    empty file behind (NTFS, and ext4 for newly created files).
    """
    tmp = path.with_name(f"{path.name}.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    for attempt in range(retries):
        try:
            os.replace(tmp, path)
            _fsync_dir(path.parent)
            return
        except PermissionError:
            if attempt == retries - 1:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.05 * (attempt + 1))


def split_name(name: str) -> tuple[str, str]:
    """Split a file name into (stem, extension), keeping ".tar.gz" and the
    other compressed tar extensions together (#95): "a.tar.gz" -> ("a", ".tar.gz")."""
    stem, suffix = os.path.splitext(name)
    inner_stem, inner = os.path.splitext(stem)
    if inner.lower() == ".tar" and inner_stem:
        return inner_stem, inner + suffix
    return stem, suffix


def resolve_conflict(destination: Path, max_retries: int = 1000) -> Path:
    """If destination already exists, append _1, _2 … until a free name is found.

    Raises RuntimeError if max_retries is exceeded (avoids an infinite loop on
    broken or adversarial filesystems).
    """
    # lexists: a dangling symlink is a name in use too (#120).
    if not os.path.lexists(destination):
        return destination

    stem, suffix = split_name(destination.name)
    parent       = destination.parent

    for counter in range(1, max_retries + 1):
        candidate = parent / f"{stem}_{counter}{suffix}"
        if not os.path.lexists(candidate):
            return candidate

    raise RuntimeError(
        f"resolve_conflict: could not find a free name for {destination.name} "
        f"after {max_retries} attempts."
    )


def csv_delimiter() -> str:
    """The list separator Excel expects on this computer (";" in many European
    locales, "," elsewhere). Read from the Windows regional settings."""
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as key:
                sep = winreg.QueryValueEx(key, "sList")[0]
            if isinstance(sep, str) and len(sep) == 1 and sep not in '"\r\n':
                return sep
        except OSError:
            pass
    return ","


def safe_expanduser(path_str: str) -> Path:
    """Expand ~ and return an absolute Path."""
    return Path(path_str).expanduser().resolve()


# ---------------------------------------------------------------------------
# Platform-aware data directory
# ---------------------------------------------------------------------------

def xdg_base_dir(env_var: str, default: Path) -> Path:
    """Return $env_var if it holds an absolute path, else default.

    The XDG Base Directory spec says relative values must be ignored.
    """
    value = os.environ.get(env_var, "")
    return Path(value) if value and os.path.isabs(value) else default


def _xdg_app_dir(env_var: str, default_base: Path) -> Path:
    """simple_organizer folder under an XDG base directory.

    Up to v3.4.2 the XDG variables were ignored. If the user has set one and
    the old folder exists while the new one does not, the old folder keeps
    being used: its history and staging manifest hold absolute paths, so
    moving it behind the user's back could orphan staged files.
    """
    legacy    = default_base / "simple_organizer"
    preferred = xdg_base_dir(env_var, default_base) / "simple_organizer"
    if preferred != legacy and not preferred.exists() and legacy.exists():
        return legacy
    return preferred


def get_data_dir() -> Path:
    """Return the OS-appropriate data directory for Simple Organizer.

    Linux/macOS : $XDG_DATA_HOME/simple_organizer (default ~/.local/share/...)
    Windows     : %APPDATA%/simple_organizer
    """
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "simple_organizer"
    return _xdg_app_dir("XDG_DATA_HOME", Path.home() / ".local" / "share")


def get_config_dir() -> Path:
    """Return the directory holding settings.json and rules.json.

    Linux/macOS : $XDG_CONFIG_HOME/simple_organizer (default ~/.config/...)
    Windows     : %APPDATA%/simple_organizer
    """
    if sys.platform == "win32":
        return get_data_dir()
    return _xdg_app_dir("XDG_CONFIG_HOME", Path.home() / ".config")


def get_downloads_dir() -> Path:
    """The user's Downloads folder, also when it was moved or has a localised name.

    Windows: the "Downloads" known folder (it can be moved to another drive in
    its properties). Linux: XDG_DOWNLOAD_DIR from ~/.config/user-dirs.dirs
    (e.g. ~/Téléchargements). Falls back to ~/Downloads.
    """
    fallback = Path.home() / "Downloads"
    if sys.platform == "win32":
        try:
            import ctypes
            import uuid
            folder_id = uuid.UUID("{374DE290-123F-4565-9164-39C4925E467B}")   # FOLDERID_Downloads
            guid = (ctypes.c_ubyte * 16).from_buffer_copy(folder_id.bytes_le)
            out = ctypes.c_wchar_p()
            shell32 = ctypes.windll.shell32  # type: ignore[attr-defined]
            if shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(out)) == 0:
                try:
                    return Path(out.value)
                finally:
                    ctypes.windll.ole32.CoTaskMemFree(out)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass
        return fallback
    try:
        config = xdg_base_dir("XDG_CONFIG_HOME", Path.home() / ".config") / "user-dirs.dirs"
        for line in config.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("XDG_DOWNLOAD_DIR="):
                value = line.split("=", 1)[1].strip().strip('"')
                value = value.replace("$HOME", str(Path.home()))
                if os.path.isabs(value) and Path(value) != Path.home():
                    return Path(value)
    except (OSError, ValueError):
        pass
    return fallback


def protected_dirs() -> list[Path]:
    """Folders that are never organised and never entered by a scan.

    Always: the folders holding settings, rules, history and staging.
    Source mode: the folder with the .py files -- it *is* the program.
    Frozen build: only the bundle folder (sys._MEIPASS). The folder that
    merely contains the exe belongs to the user and is organised normally;
    the exe itself is protected through protected_files().
    """
    candidates = [get_data_dir(), get_config_dir()]
    if getattr(sys, "frozen", False):
        bundle = getattr(sys, "_MEIPASS", None)
        if bundle:
            candidates.append(Path(bundle))
    else:
        candidates.append(Path(__file__).parent)
    dirs: list[Path] = []
    for d in candidates:
        try:
            d = d.resolve()
        except OSError:
            pass
        if d not in dirs:
            dirs.append(d)
    return dirs


def acquire_instance_lock() -> object | None:
    """Take the lock that allows only one running Simple Organizer.

    Returns an object that must be kept alive for the lifetime of the app, or
    None if another instance holds the lock. Two instances would share the
    staging manifest and history and overwrite each other's entries. The OS
    releases the lock when the process ends, even after a crash, so a left-
    over lock file never blocks a start. If the lock file cannot be created at
    all (read-only data folder), the start is not blocked.
    """
    path = get_data_dir() / "instance.lock"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(path, "a+b")
    except OSError:
        return object()
    try:
        if sys.platform == "win32":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        if exc.errno in _LOCK_HELD_ERRNOS:
            handle.close()
            return None
        # The file system cannot lock at all (e.g. NFS without a lock
        # daemon: ENOLCK). That is no sign of a second instance.
    return handle


def _show_request_path() -> Path:
    return get_data_dir() / "show.request"


def request_show() -> bool:
    """Ask the running instance to show its window (it may be hidden in the
    tray). Works the same on Windows and Linux: the running app checks for
    this file once a second. Returns False if the file cannot be written."""
    try:
        path = _show_request_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
        return True
    except OSError:
        return False


def consume_show_request() -> bool:
    """True once for every request_show() of a second start."""
    try:
        _show_request_path().unlink()
        return True
    except OSError:
        return False


# What locking reports when another process holds the lock.
_LOCK_HELD_ERRNOS = frozenset({errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK,
                               getattr(errno, "EDEADLOCK", errno.EDEADLK)})


ERROR_LOG_MAX_BYTES = 1_000_000


def append_error_log(text: str) -> Path | None:
    """Append an error report to error.log in the data folder and return its path.

    The windowed exe has no console, so this file is the only lasting trace of
    an unexpected error. When it grows past ERROR_LOG_MAX_BYTES it is rotated
    to error.log.1. Never raises.
    """
    path = get_data_dir() / "error.log"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.stat().st_size > ERROR_LOG_MAX_BYTES:
            os.replace(path, path.with_name("error.log.1"))
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"===== {time.strftime('%Y-%m-%d %H:%M:%S')} =====\n{text.rstrip()}\n\n")
        return path
    except OSError:
        return None


def protected_files() -> frozenset[str]:
    """Single files that are never moved (os.path.normcase'd): the running executable."""
    if not getattr(sys, "frozen", False):
        return frozenset()
    try:
        exe = Path(sys.executable).resolve()
    except OSError:
        exe = Path(sys.executable)
    return frozenset({os.path.normcase(str(exe))})


def is_inside(path: Path, folder: Path) -> bool:
    """Return True if path is folder itself or anywhere below it."""
    return path == folder or folder in path.parents


def risky_folder_reason(folder: Path) -> str | None:
    """Explain why organising folder could break something, or None if it looks safe.

    Flags drive roots, the home folder itself and the folder holding all home
    folders (C:\\Users, /home), program/system folders, the folders where
    programs keep their settings, and Git repositories.
    """
    try:
        p = folder.resolve()
    except OSError:
        p = folder
    if p.parent == p:
        return "is the root of a drive"
    if (p / ".git").exists():
        return "is a Git repository -- organising it would move its source files"

    home = Path.home()
    try:
        home = home.resolve()
    except OSError:
        pass
    if p == home:
        return "is your home folder"
    if p == home.parent:
        return "contains the home folders of all users"
    if home in p.parents:
        for name in (".config", ".local", ".cache", "AppData"):
            d = home / name
            if is_inside(p, d):
                return f"is inside {d}, where programs keep their settings and data"
        return None

    if sys.platform == "win32":
        candidates = [os.environ.get(v) for v in (
            "SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "ProgramData")]
    else:
        # /run and /media are left out on purpose: removable drives are mounted there.
        candidates = ["/bin", "/boot", "/dev", "/etc", "/lib", "/lib32", "/lib64", "/opt",
                      "/proc", "/root", "/sbin", "/sys", "/usr", "/var"]
        # Fedora Atomic / Bazzite keep /home and /mnt under /var.
        for allowed in ("/var/home", "/var/mnt", "/var/media"):
            if is_inside(p, Path(allowed)):
                return None
    for c in candidates:
        if not c:
            continue
        try:
            cp = Path(c).resolve()
        except OSError:
            continue
        if is_inside(p, cp):
            return f"is inside the system folder {cp}"
    return None

# ---------------------------------------------------------------------------
# Light / Dark colour palettes
# ---------------------------------------------------------------------------

LIGHT_THEME: dict[str, str] = {
    "bg":            "#f4f4f5",
    "surface":       "#ffffff",
    "surface_alt":   "#f8f8f9",
    "field":         "#f4f4f5",
    "button":        "#ffffff",
    "hover":         "#ececef",
    "border":        "#e2e2e6",
    "border_strong": "#bdbdc6",
    "fg":            "#18181b",
    "fg_dim":        "#52525b",
    "fg_muted":      "#8e8e97",
    "accent":        "#2f6db3",
    "accent_hover":  "#255c99",
    "accent_fg":     "#ffffff",
    "selection":     "#dbe7f5",
    "selection_fg":  "#18181b",
    "success":       "#1a7f37",
    "warning":       "#9a6700",
    "danger":        "#cf222e",
}

DARK_THEME: dict[str, str] = {
    "bg":            "#111113",
    "surface":       "#1a1a1d",
    "surface_alt":   "#212125",
    "field":         "#111113",
    "button":        "#26262b",
    "hover":         "#303036",
    "border":        "#2b2b30",
    "border_strong": "#3c3c43",
    "fg":            "#e4e4e7",
    "fg_dim":        "#a1a1aa",
    "fg_muted":      "#6b6b74",
    "accent":        "#3778bf",
    "accent_hover":  "#4589d4",
    "accent_fg":     "#ffffff",
    "selection":     "#1f3550",
    "selection_fg":  "#ffffff",
    "success":       "#3fb950",
    "warning":       "#d29922",
    "danger":        "#f85149",
}
