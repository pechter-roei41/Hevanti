"""No internet, or a network that gets in the way, in the middle of a lecture (System/Program/live_transcribe.py:
gemini_call, gemini_stream, _net_error, MathReader). Nothing reaches the network: urllib.request.urlopen is replaced.
It checks what the student is told when there is no connection at all and when the network interferes with the
secure connection (a certificate or a proxy), and what happens to a formula slide that could not be read meanwhile.
Any OS, a few seconds:
  python3 tools/test_offline_lecture.py"""
import os
import ssl
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp()
os.environ["BZM_DATA_DIR"] = os.path.join(tmp, "data")
os.environ["LOCALAPPDATA"] = os.path.join(tmp, "local")
os.environ["HOME"] = os.environ["USERPROFILE"] = os.path.join(tmp, "home")
os.environ["BZM_NO_BROWSER"] = "1"
sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import _parts  # noqa: E402
import live_transcribe as L  # noqa: E402
_parts.whole(L)

FAILS = []


def check(name, ok, extra=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  {extra}"))
    if not ok:
        FAILS.append(name)


REAL_URLOPEN = urllib.request.urlopen
NET = {"reason": None}
CALLS = []


def fake_urlopen(req, timeout=None, **kw):
    CALLS.append(getattr(req, "full_url", str(req)))
    raise urllib.error.URLError(NET["reason"])


urllib.request.urlopen = fake_urlopen


def raised(fn):
    try:
        fn()
    except L.MathError as e:
        return e
    return None


BODY = {"contents": [{"role": "user", "parts": [{"text": "שאלה"}]}]}

# 1. No internet at all (the Wi-Fi dropped, the cable is out)
for name, reason in (("refused", ConnectionRefusedError(10061, "refused")),
                     ("no address (DNS)", OSError(11001, "getaddrinfo failed")),
                     ("unreachable", OSError(10051, "A socket operation was attempted to an unreachable network"))):
    NET["reason"] = reason
    e = raised(lambda: L.gemini_call("models/x:generateContent", "AQ.fake", BODY, timeout=1))
    check(f"no internet ({name}): says 'no internet, try again when it is back' (not 'I will go on by myself')",
          e is not None and "אין חיבור לאינטרנט" in str(e) and "כשהחיבור יחזור" in str(e) and e.wait == 60 and not e.other and e.kind == "net", repr(e))
    e = raised(lambda: list(L.gemini_stream("AQ.fake", "gemini-x", BODY, timeout=1)))
    check(f"no internet ({name}): a streamed answer says 'אין חיבור' and to check the internet",
          e is not None and "אין חיבור לאינטרנט" in str(e) and "ממשיך לבד" not in str(e), repr(e))

# 2. A network that gets in the way (a school or office network that inspects the secure connection, a login page)
for name, reason in (("certificate", ssl.SSLCertVerificationError(1, "[SSL: CERTIFICATE_VERIFY_FAILED] self-signed certificate in certificate chain")),
                     ("ssl", ssl.SSLError(1, "[SSL: WRONG_VERSION_NUMBER] wrong version number")),
                     ("proxy", OSError("Tunnel connection failed: 407 Proxy Authentication Required"))):
    NET["reason"] = reason
    for what, fn in (("question", lambda: L.gemini_call("models/x:generateContent", "AQ.fake", BODY, timeout=1)),
                     ("streamed answer", lambda: list(L.gemini_stream("AQ.fake", "gemini-x", BODY, timeout=1)))):
        e = raised(fn)
        check(f"a network that interferes ({name}), {what}: says the network gets in the way and says to log in in a browser (a Wi-Fi login page), or another network, or the AI app, not 'no internet'",
              e is not None and "הרשת מתערבת" in str(e) and "אין חיבור" not in str(e) and "רשת אחרת" in str(e) and "בדפדפן" in str(e), repr(e))
check("...the message never shows the technical reason (SSL, certificate, proxy) to the student",
      all(w not in str(raised(lambda: L.gemini_call("m", "AQ.fake", BODY, timeout=1))) for w in ("SSL", "CERTIFICATE", "Proxy", "407")))
check("...and the key is never in the message", "AQ.fake" not in str(raised(lambda: L.gemini_call("m", "AQ.fake", BODY, timeout=1))))

# 3. A formula slide while the internet is down: tried 4 times, a minute apart, then kept aside (not dropped), and read
#    by itself once the connection is back - when another slide is read, or after MATH_NET_RETRY_S with nothing new.
lec = os.path.join(tmp, "lecture")
sd = os.path.join(lec, L.SLIDES_NAME)
os.makedirs(sd)
from PIL import Image  # noqa: E402
slides = []
for i in (1, 2, 3):
    slides.append(os.path.join(sd, f"slide_00{i}.jpg"))
    Image.new("RGB", (64, 48), "white").save(slides[-1])
slide = slides[0]

SLEPT = []
real_sleep = L.time.sleep


def fast_sleep(s):
    SLEPT.append(s)
    real_sleep(0.001)


def wait_for(cond, sec=10):
    end = time.monotonic() + sec
    while time.monotonic() < end and not cond():
        real_sleep(0.02)
    return cond()


L.time.sleep = fast_sleep
L.MATH_NET_RETRY_S = 0.5
L.math_settings = lambda: {"key": "k"}
L.read_secret = lambda v: "AQ.fake"
L.math_on = lambda s: True
NET["reason"] = ConnectionRefusedError(10061, "refused")
r = L.MathReader()
L.math_reader = lambda: r
r.worth_sending = lambda p: True
r.models_to_try = lambda key, prefer_lite=False, quick=False: ["gemini-x-lite"]
real_read = L.gemini_read
L.MATH_NET_RETRY_S = 3600   # (no retry by time in the first part)
r.start()
CALLS.clear()
r.q.put(slide)
wait_for(lambda: slide in r.pending)
check("a formula slide with no internet: tried 4 times", len(CALLS) == 4, CALLS)
check("...waiting a minute between tries (not hammering, not spending quota)", SLEPT.count(60) >= 3, SLEPT)
check("...the error says there is no internet (shown in the settings and the lecture page)", "אין חיבור" in r.status()["error"], r.status())
check("...the slide is not marked as read, and the screenshot stays", os.path.basename(slide) not in L.read_math(sd) and os.path.isfile(slide))
check("...it is kept aside to be read later, not dropped", r.pending == [slide], r.pending)

# The connection is back and the next slide is read: the one kept aside goes back to the queue and is read too
L.gemini_read = lambda path, key, model, usage=None: "$E=mc^2$"
r.q.put(slides[1])
check("connection back, a new slide read: the slide kept aside is read by itself too",
      wait_for(lambda: all(os.path.basename(x) in L.read_math(sd) for x in slides[:2])), L.read_math(sd))
check("...nothing left aside, and the error is cleared", r.pending == [] and r.status()["error"] == "", (r.pending, r.status()))

# No new slide after the connection is back (the lecture ended): the slide kept aside is tried again by time
L.gemini_read = real_read
r.q.put(slides[2])
wait_for(lambda: slides[2] in r.pending)
L.gemini_read = lambda path, key, model, usage=None: "x^2"
L.MATH_NET_RETRY_S = 0.3
r.q.put(slides[0])   # (already read: skipped; only wakes the reader so its next wait is the short one)
check("no new slide: the slide kept aside is tried again after a while and read",
      wait_for(lambda: os.path.basename(slides[2]) in L.read_math(sd), 15), (r.pending, L.read_math(sd)))

# And the saved lecture's "read the slides" still finds nothing left to send
check("...math_lecture then has nothing left to send", L.math_lecture(lec) == 0)
L.time.sleep = real_sleep
urllib.request.urlopen = REAL_URLOPEN

print("all passed" if not FAILS else f"{len(FAILS)} failed")
sys.exit(1 if FAILS else 0)
