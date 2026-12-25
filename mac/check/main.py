"""Inside the signed app (launcher.c runs this file): the real Hevanti, and a thread that plays the student. argv: <results> <repository>.
Writes result.json; the outside (run.py) plays the made-up lecture and photographs the screen when a file here asks for it."""
import json
import os
import pathlib
import shutil
import sys
import threading
import time
import traceback

OUT, REPO = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
os.environ.update(HEVANTI_MAC_APP="1")
sys.path.insert(0, str(REPO / "System/Program"))
import live_transcribe as L  # noqa: E402
M = L.MAC
R = {"steps": {}}


def until(fn, seconds):
    end = time.time() + seconds
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(0.3)
    return fn()


def step(name, ok, detail=""):
    R["steps"][name] = {"ok": bool(ok), "detail": str(detail)[:1500]}
    (OUT / "result.part").write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")


def ask(name, seconds=30):
    """Ask the outside for something (a picture, the voice, a key), and wait until it was done."""
    (OUT / f"ask-{name}").write_text("")
    until(lambda: (OUT / f"did-{name}").exists(), seconds)


def student():
    s = None
    try:
        until(lambda: L.APP.url, 60)
        L.save_settings(consent_ok=True)
        step("where the lectures are kept", "Documents" in L.LIB_DIR, L.LIB_DIR)
        until(lambda: M.UI["app"] or M.UI["quick"], 40)
        time.sleep(3)
        ask("picture-1-start")
        M.install_reader()
        step("the language files for the slides", L.ocr_ok(), L.OCR_INSTALL)
        t = time.time()
        r = L.APP.command({"action": "download_model", "lang": "he"})
        until(lambda: not L.model_gate("he"), 420)
        step("the Hebrew model was downloaded and checked", not L.model_gate("he"), (r, L.model_gate("he"), round(time.time() - t)))
        r = L.APP.command({"action": "start_live", "lang": "he", "course": "קורס לדוגמה"})
        s = until(lambda: L.APP.session, 10)
        ready = until(lambda: s.ready or s.done, 180)
        step("a lecture starts", r.get("ok") and ready and not s.done, (r, L.APP.device))
        ask("voice")
        time.sleep(35)
        ask("picture-2-lecture")
        L.APP.command({"action": "show_mini"})
        time.sleep(2)
        ask("picture-3-floating")
        marks = L.APP.mark_n
        ask("mark-key")
        step("Control+Option+M marks the moment", until(lambda: L.APP.mark_n > marks, 8), L.APP.mark_n)
        L.APP.command({"action": "hide_mini"})
        time.sleep(1.5)
        ask("picture-4-marked")
        time.sleep(35)
        L.APP.command({"action": "stop"})
        t = time.time()
        step("the lecture ends", until(lambda: s.done, 150), f"{time.time() - t:.0f} s")
        text = pathlib.Path(s.transcript).read_text(encoding="utf-8")
        R["transcript"] = text
        slides = pathlib.Path(s.transcript).parent / L.SLIDES_NAME
        names = sorted(p.name for p in slides.glob("*") if p.suffix in (".jpg", ".png")) if slides.is_dir() else []
        step("both slides were photographed", len(names) >= 2, names)
        until(lambda: len(L.read_ocr(str(slides))) >= len(names), 60)
        R["slides_text"] = L.read_ocr(str(slides))
        for n in names:
            shutil.copy(slides / n, OUT / ("slide-" + n))
        time.sleep(2)
        ask("picture-5-after")
        M._reopen()
        time.sleep(4)
        ask("picture-6-home")
    except Exception:
        step("the check itself", False, traceback.format_exc())
    finally:
        try:
            R["error_log"] = open(L.ERROR_LOG, encoding="utf-8").read()[-3000:] if os.path.exists(L.ERROR_LOG) else ""
            R["permissions"] = {"sound": M.sound_allowed(), "screen": M.screen_allowed()}
        finally:
            (OUT / "result.json.part").write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(OUT / "result.json.part", OUT / "result.json")
            L.APP.quit_evt.set()


sys.argv = sys.argv[:1]
threading.Thread(target=student, daemon=True).start()
M.run(L.main)
