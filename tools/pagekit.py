"""Shared by test_marks.py, test_model_pins.py and test_privacy_gate.py (not a test itself): a made-up library with fixed data
and the program imported on a temporary folder (no key, no network).
"""
import datetime
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROGRAM = os.path.join(HERE, "System", "Program")
FIXED_NOW = datetime.datetime(2026, 11, 17, 12, tzinfo=datetime.timezone.utc).timestamp()
NEWEST = "חדוא 1/2026-11-13 12-00 הרצאה"
COURSE = "חדוא 1"

LECS = [("מבוא למדעי המחשב", "2026-11-10 10-00 הרצאה", "2026-11-10 10:00", 0),
        ("מבוא למדעי המחשב", "2026-11-12 10-00 הרצאה", "2026-11-12 10:00", 0),
        (COURSE, "2026-11-11 12-00 הרצאה", "2026-11-11 12:00", 0),
        (COURSE, "2026-11-13 12-00 הרצאה", "2026-11-13 12:00", 2)]


def boot(app=True):
    """Temporary data and local folders, the made-up library, and the imported program. Returns the module."""
    tmp = tempfile.mkdtemp()
    os.environ.update(BZM_DATA_DIR=os.path.join(tmp, "data"), LOCALAPPDATA=os.path.join(tmp, "local"), BZM_NO_BROWSER="1",
                      PYTHONUTF8="1", TZ="UTC")
    os.makedirs(os.environ["BZM_DATA_DIR"])
    os.makedirs(os.environ["LOCALAPPDATA"])
    sys.path.insert(0, PROGRAM)
    import _parts
    import live_transcribe as L
    _parts.whole(L)
    for i, (c, name, when, marks) in enumerate(LECS):
        d = os.path.join(L.LIB_DIR, c, name)
        os.makedirs(os.path.join(d, "שקופיות"), exist_ok=True)
        rows = [f"# תמלול הרצאה (עברית) - התחלה {when}",
                "[10:01:00 | +0:01:00] היום נדבר על נגזרות של פונקציות מורכבות.",
                "[10:02:00 | +0:02:00] כלל השרשרת אומר שגוזרים את החיצונית ואז כופלים בפנימית."]
        if marks:
            rows += ["[10:02:30 | +0:02:30] [סימון: חשוב]", "[10:03:00 | +0:03:00] בואו נראה דוגמה עם סינוס.",
                     "[10:04:00 | +0:04:00] [סימון: חשוב]"]
        with open(os.path.join(d, name + ".txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(rows) + "\n")
        t = FIXED_NOW - (len(LECS) - i) * 86400
        os.utime(os.path.join(d, name + ".txt"), (t, t))
    L.save_settings(consent_ok=True)
    return L
