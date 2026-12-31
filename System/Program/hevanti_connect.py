# -*- coding: utf-8 -*-
# הבנתי (Hevanti) - lectures, transcribed live or from a recording
# Copyright (c) 2026 Hevanti. MIT License, see LICENSE.txt
"""A part of live_transcribe.py (the rules for a part: docs/internals.md): writing Hevanti into the settings of the AI apps on this computer (Claude for
desktop, ChatGPT/Codex, Antigravity and Gemini CLI), and taking it out of them. Only our entry is added or removed; the rest of the file is theirs."""
import json
import os
import re
import sys

from hevanti_base import LIB_DIR, save_error, SCRIPT_DIR

# ---------- connecting the student's AI app to Hevanti ----------
# Hevanti has no AI of its own. The student's own AI app on this computer gets a small "connector"
# (an MCP server: hevanti_mcp.py) that lets it read what is happening in the lecture right now - the last
# minutes, the slide on the screen, the whole transcript - so a question can be asked straight in the AI's
# own window. One button per app, the same for all three:
#   Claude  - Claude for desktop reads its MCP servers from claude_desktop_config.json
#   ChatGPT - ChatGPT for Windows (Codex) reads them from ~/.codex/config.toml
#   Gemini  - the Gemini app for Windows cannot use local files or connectors yet (Sept 2026)
MCP_SCRIPT = os.path.join(SCRIPT_DIR, "hevanti_mcp.py")
MCP_NAME = "hevanti"
AI_APPS = ("claude", "chatgpt", "gemini")


def _mcp_entry():
    return {"command": sys.executable, "args": [MCP_SCRIPT, "--lib", LIB_DIR],
            "env": {"PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}}


def claude_config_paths():
    """Claude for desktop's config: the usual installer, and the Microsoft Store (MSIX) copy."""
    import glob
    out = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        out.append(os.path.join(appdata, "Claude", "claude_desktop_config.json"))
    local = os.environ.get("LOCALAPPDATA")
    if local:
        # the folder, not the file: a Store copy that has not written its config yet was not found, so it could not be connected (7.12.2026)
        out += [os.path.join(d, "claude_desktop_config.json")
                for d in glob.glob(os.path.join(local, "Packages", "Claude_*", "LocalCache", "Roaming", "Claude")) if os.path.isdir(d)]
    return out


def gemini_config_path():
    """Gemini CLI's user settings (~/.gemini/settings.json). Gemini CLI stopped serving
    personal Google accounts on 18.6.2026; it is still written for school/work accounts that use it."""
    home = os.environ.get("BZM_GEMINI_DIR") or os.path.join(os.path.expanduser("~"), ".gemini")
    return os.path.join(home, "settings.json")


def antigravity_config_path():
    """Antigravity CLI (agy) - Google's terminal Gemini since June 2026 - reads its MCP servers from
    ~/.gemini/config/mcp_config.json ({"mcpServers": {...}}, the same shape as Claude's)."""
    home = os.environ.get("BZM_GEMINI_DIR") or os.path.join(os.path.expanduser("~"), ".gemini")
    return os.path.join(home, "config", "mcp_config.json")


def gemini_cli_found():
    import shutil
    return bool(shutil.which("agy") or shutil.which("gemini")) or os.path.isdir(os.path.dirname(gemini_config_path()))


def gemini_connected():
    for p in (antigravity_config_path(), gemini_config_path()):
        d = _read_json(p) or {}
        if isinstance(d.get("mcpServers"), dict) and MCP_NAME in d["mcpServers"]:
            return True
    return False


def _json_servers_set(p, entry, on, name):
    d = _read_json(p)
    if d is None:
        return {"ok": False, "error": f"קובץ ההגדרות של {name} לא תקין, אז לא שיניתי אותו: {p}"}
    servers = d.get("mcpServers") if isinstance(d.get("mcpServers"), dict) else {}
    if on:
        servers[MCP_NAME] = entry
    elif MCP_NAME in servers:
        del servers[MCP_NAME]
    else:
        return {"ok": True}
    d["mcpServers"] = servers
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if os.path.exists(p):
            _backup_once(p)
        _write_text(p, json.dumps(d, ensure_ascii=False, indent=2) + "\n")
    except OSError:
        save_error("gemini config")
        return {"ok": False, "error": f"לא הצלחתי לכתוב את ההגדרות של {name}."}
    return {"ok": True}


def gemini_set(on):
    """Antigravity CLI (agy) first, and Gemini CLI too (school/work accounts); other settings are kept."""
    a = _json_servers_set(antigravity_config_path(), _mcp_entry(), on, "Antigravity CLI")
    g = {"ok": True}
    if on or os.path.exists(gemini_config_path()):
        g = _json_servers_set(gemini_config_path(), dict(_mcp_entry(), timeout=60000), on, "Gemini CLI")
    return a if not a.get("ok") else g if not g.get("ok") else {"ok": True}


def codex_config_path():
    home = os.environ.get("CODEX_HOME") or os.path.join(os.path.expanduser("~"), ".codex")
    return os.path.join(home, "config.toml")


def _backup_once(path):
    import shutil
    bak = path + ".before-hevanti"
    if os.path.isfile(path) and not os.path.exists(bak):
        try:
            shutil.copy2(path, bak)
        except OSError:
            pass


def _read_json(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return None  # there but not readable as JSON - don't touch it


def _write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp-hevanti"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def claude_connected():
    for p in claude_config_paths():
        d = _read_json(p)
        if d and isinstance(d.get("mcpServers"), dict) and MCP_NAME in d["mcpServers"]:
            return True
    return False


def claude_installed():
    return any(os.path.isdir(os.path.dirname(p)) for p in claude_config_paths())


def claude_set(on):
    paths = [p for p in claude_config_paths() if os.path.isdir(os.path.dirname(p))]
    if on and not paths:
        return {"ok": False, "error": "לא מצאתי את Claude למחשב. התקינו אותו מ-claude.ai/download, היכנסו לחשבון, "
                                      "ואז לחצו שוב על \"חיבור\"."}
    for p in paths:
        d = _read_json(p)
        if d is None:
            return {"ok": False, "error": f"קובץ ההגדרות של Claude לא תקין, אז לא שיניתי אותו: {p}"}
        servers = d.get("mcpServers") if isinstance(d.get("mcpServers"), dict) else {}
        if on:
            servers[MCP_NAME] = _mcp_entry()
        elif MCP_NAME in servers:
            del servers[MCP_NAME]
        else:
            continue
        d["mcpServers"] = servers
        _backup_once(p)
        try:
            _write_text(p, json.dumps(d, ensure_ascii=False, indent=2) + "\n")
        except OSError:
            save_error("claude config")
            return {"ok": False, "error": "לא הצלחתי לכתוב את ההגדרות של Claude. סגרו את Claude ונסו שוב."}
    return {"ok": True}


_TOML_HEAD = re.compile(r"^\s*\[mcp_servers\.(?:hevanti|\"hevanti\")\]\s*$")


def _toml_without_hevanti(text):
    """config.toml without our [mcp_servers.hevanti] table (and its sub-tables)."""
    out, skip = [], False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("["):
            skip = bool(_TOML_HEAD.match(line)) or s.startswith("[mcp_servers.hevanti.")
        if not skip:
            out.append(line)
    return "\n".join(out).rstrip("\n")


def _toml_str(s):
    s = str(s)
    if "'" not in s and "\n" not in s:
        return "'" + s + "'"  # a literal string: Windows backslashes stay as they are
    return json.dumps(s, ensure_ascii=False)


def chatgpt_connected():
    try:
        with open(codex_config_path(), encoding="utf-8-sig") as f:
            return any(_TOML_HEAD.match(line) for line in f)
    except OSError:
        return False


def chatgpt_set(on):
    path = codex_config_path()
    try:
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
    except FileNotFoundError:
        text = ""
    except OSError:
        return {"ok": False, "error": "לא הצלחתי לקרוא את ההגדרות של ChatGPT (Codex)."}
    base = _toml_without_hevanti(text)
    if on:
        e = _mcp_entry()
        block = ["[mcp_servers.hevanti]", f"command = {_toml_str(e['command'])}",
                 "args = [" + ", ".join(_toml_str(a) for a in e["args"]) + "]",
                 "env = { " + ", ".join(f"{k} = {_toml_str(v)}" for k, v in e["env"].items()) + " }"]
        new = (base + "\n\n" if base else "") + "\n".join(block) + "\n"
    else:
        if base == text.rstrip("\n"):
            return {"ok": True}
        new = base + "\n" if base else ""
    _backup_once(path)
    try:
        _write_text(path, new)
    except OSError:
        save_error("codex config")
        return {"ok": False, "error": "לא הצלחתי לכתוב את ההגדרות של ChatGPT. סגרו את ChatGPT ונסו שוב."}
    return {"ok": True}


def connect_status():
    return {"claude": claude_connected(), "chatgpt": chatgpt_connected(), "gemini": gemini_connected(),
            "claude_found": claude_installed(), "gemini_found": gemini_cli_found()}


CONNECT_NEXT = {
    "claude": "מחובר. עכשיו סגרו את Claude למחשב לגמרי (גם מהאייקון ליד השעון) ופתחו אותו שוב. "
              "מהפעם הבאה אפשר פשוט לשאול אותו \"מה המרצה אמר עכשיו?\" או \"מה כתוב בשקף?\".",
    "chatgpt": "מחובר. עכשיו סגרו את ChatGPT למחשב ופתחו אותו שוב, עברו למצב Codex, ושאלו שם "
               "\"מה המרצה אמר עכשיו?\". (צריך את ChatGPT ל-Windows מ-chatgpt.com/download.)",
    "gemini": "מחובר ל-Antigravity CLI (Gemini בחלון פקודות, agy). בדף של כל קורס יש \"פתיחת Gemini בקורס\": "
              "חלון פקודות נפתח כבר בתוך הקורס. בפעם הראשונה הוא שואל אם לאשר את הכלים של הבנתי - אשרו תמיד. "
              "אין עדיין Antigravity CLI? פעם אחת ב-PowerShell: irm https://antigravity.google/cli/install.ps1 | iex . "
}


def connect_app(app, on=True):
    app = str(app or "")
    if app not in AI_APPS:
        return {"ok": False, "error": "לא מוכר."}
    out = {"claude": claude_set, "chatgpt": chatgpt_set, "gemini": gemini_set}[app](on)
    out["status"] = connect_status()
    if out.get("ok"):
        out["next"] = CONNECT_NEXT[app] if on else "החיבור הוסר. כדי שזה ייכנס לתוקף: סגרו ופתחו שוב את " + \
            {"claude": "Claude", "chatgpt": "ChatGPT", "gemini": "Gemini (agy)"}[app] + "."
    return out


def refresh_connections():
    """The Hevanti folder moved (or Python changed) since connecting: point the connections at the new place."""
    want = _mcp_entry()
    try:
        for p in claude_config_paths():
            d = _read_json(p)
            cur = d.get("mcpServers", {}).get(MCP_NAME) if d else None
            if isinstance(cur, dict) and (cur.get("command"), cur.get("args")) != (want["command"], want["args"]):
                claude_set(True)
                break
        if chatgpt_connected():
            with open(codex_config_path(), encoding="utf-8-sig") as f:
                text = f.read()
            if _toml_str(MCP_SCRIPT) not in text or _toml_str(want["command"]) not in text or _toml_str(LIB_DIR) not in text:
                chatgpt_set(True)
        for gp in (antigravity_config_path(), gemini_config_path()):
            g = (_read_json(gp) or {}).get("mcpServers") or {}
            cur = g.get(MCP_NAME) if isinstance(g, dict) else None
            if isinstance(cur, dict) and (cur.get("command"), cur.get("args")) != (want["command"], want["args"]):
                gemini_set(True)
                break
    except Exception:
        save_error("refresh connections")
