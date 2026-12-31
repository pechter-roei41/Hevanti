# -*- coding: utf-8 -*-
# הבנתי (Hevanti) - the Mac side. Copyright (c) 2026 Hevanti. MIT License, see LICENSE.txt
"""Everything that only a Mac does (Apple silicon, macOS 15 and up). live_transcribe.py loads this file on a Mac only, as MAC, and
where Windows' own code cannot work it has a short branch to a function here. The Windows packages do not carry this file.

`L` is live_transcribe itself (set at the end of its own loading): the settings, the log, the app."""
import os
import subprocess
import sys

L = None   # live_transcribe, once it has loaded


def bind(module):
    global L
    L = module


# ---------- folders, settings, console ----------
def setup_env():
    """Hevanti keeps its own files under %LOCALAPPDATA%\\Hevanti and finds Claude's settings under %APPDATA%. On a Mac both are
    ~/Library/Application Support (Claude for Mac keeps its settings there too). A test that sets its own folders keeps them."""
    support = os.path.join(os.path.expanduser("~"), "Library", "Application Support")
    os.environ.setdefault("LOCALAPPDATA", support)
    os.environ.setdefault("APPDATA", support)
    if os.environ.get("USER"):
        os.environ.setdefault("USERNAME", os.environ["USER"])   # (taken out of a problem report: scrub_user)


def installed():
    """True when Hevanti runs inside its own .app (the shell says so): the lectures then go to Documents, not next to the program."""
    return os.environ.get("HEVANTI_MAC_APP") == "1"


def model_dir():
    d = os.path.join(os.environ["LOCALAPPDATA"], "Hevanti", "models")
    os.makedirs(d, exist_ok=True)
    return d


def hide_file(path):
    """Hidden in Finder; it can still be opened and written like any other file."""
    import stat
    try:
        os.chflags(str(path), os.stat(path).st_flags | stat.UF_HIDDEN)
    except OSError:
        pass


def same_folder(a, b):
    """One folder under two names: a Mac's disk ignores upper and lower case, like Windows, but os.path.normcase knows only Windows."""
    try:
        return os.path.samefile(a, b)
    except OSError:   # (one of them is not there)
        return False


def to_trash(path):
    """Move a folder to the Mac's Trash. True when it is there."""
    from Foundation import NSURL, NSFileManager
    ok, _where, _error = NSFileManager.defaultManager().trashItemAtURL_resultingItemURL_error_(NSURL.fileURLWithPath_(path), None, None)
    return bool(ok) and not os.path.exists(path)


def wait_key():
    """Only when Hevanti was started from a terminal: the app itself has no black window to keep open."""
    if sys.stdin is not None and sys.stdin.isatty():
        input()


def open_path(path):
    subprocess.run(["open", path], check=True, timeout=20)


PICK_SCRIPT = ('activate\n'
               'POSIX path of (choose file with prompt "בחירת הקלטה" of type {"public.movie", "public.audio", "public.data"})')


def pick_file():
    """The Mac's own "open file" window. The chosen path, or "" (cancelled)."""
    r = subprocess.run(["osascript", "-e", PICK_SCRIPT], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (r.stdout or "").strip()


def _sysctl(name):
    try:
        r = subprocess.run(["/usr/sbin/sysctl", "-n", name], capture_output=True, text=True, timeout=5)
        return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def ram_gb():
    n = _sysctl("hw.memsize")
    return round(int(n) / 2 ** 30) if n.isdigit() else None


def cpu_name():
    return _sysctl("machdep.cpu.brand_string")   # "Apple M1"


def cloud_folders():
    """[(label, folder)] of Google Drive and OneDrive: a Mac keeps them all in ~/Library/CloudStorage."""
    root = os.path.join(os.path.expanduser("~"), "Library", "CloudStorage")
    out = []
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return out
    for n in names:
        p = os.path.join(root, n)
        if n.startswith("GoogleDrive-"):
            for my in ("My Drive", "האחסון שלי"):
                if os.path.isdir(os.path.join(p, my)):
                    out.append(("Google Drive", os.path.join(p, my)))
        elif n.startswith("OneDrive") and os.path.isdir(p):
            out.append(("OneDrive", p))
    return sorted(out, key=lambda x: x[0] != "Google Drive")


_LOCK = []   # the open lock file: held for as long as Hevanti runs, and let go by the Mac however Hevanti ends


def another_running():
    import fcntl
    if os.environ.get("BZM_FAKE_RUNNING") == "1":   # tests
        return True
    folder = os.path.join(os.environ["LOCALAPPDATA"], "Hevanti")
    os.makedirs(folder, exist_ok=True)
    f = open(os.path.join(folder, "running.lock"), "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return True
    _LOCK.append(f)
    return False


# ---------- the key: encrypted, as on Windows ----------
# Windows' DPAPI encrypts with a secret that only this user's Windows holds. Here that secret is 32 random bytes in the Mac's keychain,
# and the settings file holds the key encrypted with it (AES-256, and an HMAC that refuses a changed text), both from Apple's own library.
# So settings.json, its copies and every check on them work as on Windows, and a copy of the file on another computer opens nothing.
_SECRET = {}
_NOT_FOUND, _DUPLICATE = -25300, -25299   # errSecItemNotFound, errSecDuplicateItem


def _keychain_item():
    import Security as S
    return S, {S.kSecClass: S.kSecClassGenericPassword, S.kSecAttrAccount: "settings",
               S.kSecAttrService: "Hevanti (test)" if os.environ.get("BZM_DATA_DIR") else "Hevanti"}


def _secret(create):
    """The 32 bytes from the keychain; made once, only when there are none. A keychain that refuses is an error, never "none"."""
    if "key" in _SECRET:
        return _SECRET["key"]
    S, item = _keychain_item()

    def look():
        status, data = S.SecItemCopyMatching({**item, S.kSecReturnData: True, S.kSecMatchLimit: S.kSecMatchLimitOne}, None)
        return status, bytes(data) if status == 0 else b""
    status, key = look()
    if status == _NOT_FOUND and create:
        added, _ = S.SecItemAdd({**item, S.kSecAttrLabel: "Hevanti", S.kSecValueData: os.urandom(32)}, None)
        if added not in (0, _DUPLICATE):
            raise OSError(f"keychain: {added}")
        status, key = look()   # (what the keychain really holds, not what was sent to it)
    if status != 0 or len(key) != 32:
        raise OSError(f"keychain: {status}")
    _SECRET["key"] = key
    return key


def _aes(data, key, iv, encrypt):
    import ctypes
    lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
    size = ctypes.c_size_t
    lib.CCCrypt.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_char_p, size, ctypes.c_char_p, ctypes.c_char_p, size,
                            ctypes.c_void_p, size, ctypes.POINTER(size)]
    out, n = ctypes.create_string_buffer(len(data) + 16), size()
    if lib.CCCrypt(0 if encrypt else 1, 0, 1, key, len(key), iv, data, len(data), out, len(out), ctypes.byref(n)):   # AES, CBC with PKCS7 padding
        raise OSError("CCCrypt")
    return out.raw[:n.value]


def protect(data, on):
    """Encrypt (on) or decrypt bytes, for this user on this Mac only. OSError when it cannot be done."""
    import hashlib
    import hmac
    key = _secret(create=on)
    for_text, for_seal = (hmac.new(key, b, hashlib.sha256).digest() for b in (b"text", b"seal"))
    if on:
        iv = os.urandom(16)
        body = iv + _aes(data, for_text, iv, True)
        return body + hmac.new(for_seal, body, hashlib.sha256).digest()
    body, seal = data[:-32], data[-32:]
    if len(body) < 32 or not hmac.compare_digest(seal, hmac.new(for_seal, body, hashlib.sha256).digest()):
        raise OSError("not encrypted on this Mac")
    return _aes(body[16:], for_text, body[:16], False)


def forget_secret():
    """Hevanti is removed: its secret leaves the keychain, and whatever was encrypted with it can never be read again."""
    _SECRET.clear()
    S, item = _keychain_item()
    return S.SecItemDelete(item) in (0, _NOT_FOUND)
