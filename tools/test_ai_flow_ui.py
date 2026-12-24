"""The page's side of the question flow, in a real browser: the answer is written under the question, and when Gemini's free quota
is used up the page says so and offers the student's own AI apps (ChatGPT, Gemini, Claude) with the same question, the one used
last first - in the app's ask box and in the floating window. Against a made-up Gemini on this computer; the AI sites are not
opened for real. Needs Playwright and Edge or Chrome; skips when missing. To use another Chromium: HEVANTI_TEST_CHROMIUM=<path>.
  python3 tools/test_ai_flow_ui.py"""
import json
import time
import os
import re
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    import _browser
    _browser.skip_or_fail("playwright is not installed")
import _browser
_browser.quiet_close()
TMP = tempfile.mkdtemp()
os.environ["BZM_DATA_DIR"] = os.path.join(TMP, "data")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "local")
os.environ["BZM_GEMINI_DIR"] = os.path.join(TMP, "gemini")
# (HOME and USERPROFILE are NOT changed here: Playwright finds Edge and keeps its own files under them on Windows, and with them
# moved the browser was not found there - the test skipped, green, without running)
os.environ["BZM_NO_BROWSER"] = "1"
os.makedirs(os.environ["BZM_DATA_DIR"])
os.makedirs(os.environ["LOCALAPPDATA"])

# ---- a made-up Gemini: every model answers, or says "quota" (this minute / today), or is busy ----
MODELS = ["gemini-flash-latest", "gemini-2.5-flash", "gemini-2.5-flash-lite"]
MODE = {"stream": "ok"}
HIT = []   # the models that were asked for an answer


def error(code, msg, details=()):
    return json.dumps({"error": {"code": code, "message": msg, "status": "X", "details": list(details)}}).encode("utf-8")


def quota(day):
    qid = "GenerateRequestsPerDayPerProjectPerModel-FreeTier" if day else "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"
    d = [{"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [{"quotaId": qid}]}]
    if not day:
        d.append({"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "37s"})
    return error(429, "Resource has been exhausted (e.g. check quota).", d)


class Fake(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *a):
        pass

    def _reply(self, code, body, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        ms = [{"name": "models/" + m, "supportedGenerationMethods": ["generateContent", "streamGenerateContent"]} for m in MODELS]
        self._reply(200, json.dumps({"models": ms}).encode("utf-8")) if "/models" in self.path else self._reply(404, b"{}")

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if "streamGenerateContent" not in self.path:
            return self._reply(200, json.dumps({"candidates": [{"content": {"parts": [{"text": "OK"}]}}]}).encode("utf-8"))
        HIT.append(self.path.split("/models/")[-1].split(":")[0])
        mode = MODE["stream"]
        if mode == "slow":
            time.sleep(1.5)
        if mode == "cut":   # it stops in the middle, with no error and no reason
            return self._reply(200, ("data: " + json.dumps({"candidates": [{"content": {"parts": [{"text": "בהרצאה "}]}}]}) + "\n\n").encode("utf-8"), "text/event-stream")
        if mode.startswith("quota"):
            return self._reply(429, quota(mode == "quota-day"))
        if mode == "503":
            return self._reply(503, error(503, "The model is overloaded."))
        chunks = "".join("data: " + json.dumps({"candidates": [{"content": {"parts": [{"text": t}]}, **({"finishReason": "STOP"} if t == "לכולם" else {})}]},
                                               ensure_ascii=False) + "\n\n"
                         for t in ("שלום ", "לכולם"))   # (Gemini closes a whole answer with STOP)
        self._reply(200, chunks.encode("utf-8"), "text/event-stream")


fake = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
fake.daemon_threads = True
threading.Thread(target=fake.serve_forever, daemon=True).start()
os.environ["HEVANTI_GEMINI_URL"] = f"http://127.0.0.1:{fake.server_address[1]}/v1beta"

sys.path.insert(0, os.path.join(HERE, "System", "Program"))
import live_transcribe as L  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + str(detail)[:500]), flush=True)
    if not ok:
        fails.append(name)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title={name}::" + str(detail)[:300].replace("\n", " | "))


L.save_settings(math={"key": L.keep_secret("AQ.fake"), "ask": True})
reader = L.math_reader()
# No AI app counts as installed: on a computer that has Claude Desktop (this one) the page opens the app and not a window, the test waits for a
# window that never comes - and the test would start the real app. (Found 12.11.2026: it failed only on that computer.)
L._AI_APPS.update(ids={}, at=time.time() + 10 ** 9, busy=False)
L.MODEL_DL["he"]["state"] = L.MODEL_DL["en"]["state"] = "ready"   # (no model here: the pages are not on the first-run download step)
srv = L.AppServer()
assert srv.start()
url = srv.url.rstrip("/")


def reset():
    """No model is resting, and the usual order."""
    reader.cool.clear()
    reader.order, reader.model, reader.misses, reader.quota_err = list(MODELS), MODELS[0], 0, None


def launch(p):
    exe = os.environ.get("HEVANTI_TEST_CHROMIUM")
    tries = ([{"executable_path": exe}] if exe else []) + [{"channel": "msedge"}, {"channel": "chrome"}, {}]
    why = []
    for kw in tries:
        try:
            return p.chromium.launch(headless=True, args=["--no-sandbox"] if exe else [], **kw)
        except Exception as e:
            why.append(f"{kw or 'default'}: {str(e).splitlines()[0][:160] if str(e) else e.__class__.__name__}")
    print("no browser could be started:\n  " + "\n  ".join(why))
    return None


with sync_playwright() as p:
    b = launch(p)
    if b is None:
        import _browser
        _browser.skip_or_fail("no browser for Playwright")
    ctx = b.new_context(viewport={"width": 1100, "height": 900}, locale="he-IL", permissions=["clipboard-read", "clipboard-write"])
    # the AI sites are not opened for real: whatever is not this computer gets an empty page
    ctx.route(re.compile(r"^https?://(?!127\.0\.0\.1)"), lambda r: r.fulfill(status=200, content_type="text/html", body="<html></html>"))

    def page(path="/"):
        pg = ctx.new_page()
        pg.errs, pg.cmds = [], []
        pg.on("pageerror", lambda e: pg.errs.append(str(e)))
        pg.on("request", lambda r: pg.cmds.append(r.post_data) if r.url.endswith("/api/cmd") and r.post_data else None)
        pg.goto(url + path)
        pg.wait_for_timeout(1200)
        pg.evaluate("document.querySelectorAll('.modal').forEach(m => { m.hidden = true })")
        pg.evaluate("localStorage.removeItem('bzm.ai')")
        return pg

    # ---------------------------------------------------------------- the app's ask box
    pg = page()
    pg.evaluate("""() => { window.__d = document.createElement('div'); document.body.appendChild(window.__d);
      window.__a = BZMAsk.mount(window.__d, {context: q => 'הקשר מההרצאה: ' + q, toast() {}}); BZMAsk.setBuiltin(true); }""")
    alt = "() => [...__d.querySelectorAll('.alt-box .ais button')].map(b => b.textContent)"

    reset()
    MODE["stream"] = "ok"
    pg.evaluate("__a.askHere('מה זה גבול?')")
    ans = pg.evaluate("[...__d.querySelectorAll('.qa .a')].map(x => x.textContent)")
    check("an answer is written under the question", ans == ["שלום לכולם"], ans)
    check("...and no other AI is offered", pg.evaluate("__d.querySelectorAll('.alt-box').length") == 0)

    reset()
    MODE["stream"] = "quota-min"
    pg.evaluate("__a.askHere('מה זה גבול?')")
    err = pg.evaluate("[...__d.querySelectorAll('.qa.err .a')].map(x => x.textContent)")
    check("the quota is used up: the page says so", len(err) == 1 and "מכסה" in err[0], err)
    box = pg.evaluate("(__d.querySelector('.alt-box') || {}).textContent || ''")
    check("...and offers to go on in another AI app, with the same question and context",
          "להמשיך עכשיו באפליקציית AI אחרת" in box and "עוד כ-" in box and "שניות" in box, box)
    check("...ChatGPT, Gemini and Claude", pg.evaluate(alt) == ["ChatGPT", "Gemini", "Claude"], pg.evaluate(alt))
    with pg.expect_popup() as pop:
        pg.click(".alt-box .ais button:has-text('Claude')")
    popup = pop.value
    pg.wait_for_timeout(500)
    copied = pg.evaluate("navigator.clipboard.readText()")
    check("a click copies the question with its context", copied == "הקשר מההרצאה: מה זה גבול?", copied)
    check("...and opens that AI", popup.url.startswith("https://claude.ai/"), popup.url)
    check("...and Hevanti remembers it was the last one used", pg.evaluate("localStorage.getItem('bzm.ai')") == "claude")
    popup.close()

    reset()
    pg.evaluate("__a.askHere('שאלה נוספת')")
    names = pg.evaluate("[...[...__d.querySelectorAll('.qa')].pop().querySelectorAll('.alt-box .ais button')].map(b => b.textContent)")
    last_cls = pg.evaluate("[...__d.querySelectorAll('.qa')].pop().querySelector('.alt-box .ais button').className")
    check("the next time the AI used last is first", names[:1] == ["Claude"] and "last" in last_cls, (names, last_cls))

    reset()
    MODE["stream"] = "quota-day"
    pg.evaluate("__a.askHere('עוד שאלה')")
    box = pg.evaluate("[...__d.querySelectorAll('.alt-box')].pop().textContent")
    check("the day's quota: it says it is for today, not for a moment", "של היום נגמרה" in box and "שניות" not in box, box)

    reset()
    MODE["stream"] = "503"
    before = pg.evaluate("__d.querySelectorAll('.alt-box').length")
    pg.evaluate("__a.askHere('שאלה בזמן עומס')")
    err = pg.evaluate("[...__d.querySelectorAll('.qa.err .a')].pop().textContent")
    check("Gemini busy (not the quota): the page says so", "עמוס" in err, err)
    # (asking again drops the earlier failed blocks, with their offers: 17.12.2026 - so the new block itself is what is checked)
    check("...and offers no other AI (it is not the quota)", pg.evaluate("[...__d.querySelectorAll('.qa')].pop().querySelectorAll('.alt-box').length") == 0, before)
    AGAIN = "[...__d.querySelectorAll('.qa')].pop().querySelectorAll('button.again').length"
    check("...and a button asks the same question again (24.12.2026)", pg.evaluate(AGAIN) == 1)
    reset()
    MODE["stream"] = "cut"
    n = pg.evaluate("__d.querySelectorAll('.qa').length")
    sent = []
    pg.on("request", lambda r: sent.append(json.loads(r.post_data)["question"]) if r.url.endswith("/api/ask") else None)
    pg.click("button.again")
    pg.wait_for_function("(() => { const q = [...__d.querySelectorAll('.qa')].pop(); return q.textContent.includes('נקטעה') && q.querySelector('button.again'); })()", timeout=15000)
    if os.environ.get("ASK_SHOTS"):
        os.makedirs(os.environ["ASK_SHOTS"], exist_ok=True)
        pg.locator(".qa").last.screenshot(path=os.path.join(os.environ["ASK_SHOTS"], "ask-again.png"))
    check("...the same words, in place of the failed one", sent == ["שאלה בזמן עומס"] and pg.evaluate("__d.querySelectorAll('.qa').length") == n, (sent, n))
    reset()
    MODE["stream"] = "ok"
    pg.click("button.again")
    pg.wait_for_function("[...__d.querySelectorAll('.qa .a')].pop().textContent === 'שלום לכולם'", timeout=15000)
    check("an answer that was cut: the button asks again, and the whole answer takes its place, with no button",
          sent == ["שאלה בזמן עומס"] * 2 and pg.evaluate("__d.querySelectorAll('.qa').length") == n and pg.evaluate(AGAIN) == 0, sent)
    # the send button names who answers (17.12.2026, a real run: it said "Gemini" while Claude was answering through the subscription)
    TIP = "__d.querySelector('button.here').title"
    check("the send button: with the key, Gemini answers here", pg.evaluate(TIP).startswith("Gemini עונה כאן"), pg.evaluate(TIP))
    pg.evaluate("""BZMAsk.setWho({cli_ok: true, via: 'claude', cli_apps: {claude: {name: 'Claude'}, codex: {name: 'ChatGPT'}}})""")
    check("...through the Claude subscription it says Claude", pg.evaluate(TIP).startswith("Claude עונה כאן") and "Gemini" not in pg.evaluate(TIP), pg.evaluate(TIP))
    pg.evaluate("""BZMAsk.setWho({cli_ok: true, via: 'codex', cli_apps: {claude: {name: 'Claude'}, codex: {name: 'ChatGPT'}}})""")
    check("...through ChatGPT it says ChatGPT", pg.evaluate(TIP).startswith("ChatGPT עונה כאן"), pg.evaluate(TIP))
    HINT = "(__d.querySelector('p.hint') || {}).textContent || ''"
    check("...and so does the line under the box", "ChatGPT עונה בתוך הבנתי" in pg.evaluate(HINT) and "Gemini" not in pg.evaluate(HINT), pg.evaluate(HINT))
    pg.evaluate("""BZMAsk.setWho({cli_ok: false, via: 'codex', cli_apps: {codex: {name: 'ChatGPT'}}})""")
    check("...a subscription chosen but not on this computer: back to Gemini (the key)", pg.evaluate(TIP).startswith("Gemini עונה כאן"), pg.evaluate(TIP))
    check("the ask box: no script errors", pg.errs == [], pg.errs)

    # ---------------------------------------------------------------- the floating window
    # It does not keep the lecture: what is copied to ChatGPT / Gemini / Claude is asked from Hevanti (/api/mini_context) - the
    # question with the last minutes, the same text the lecture page copies. (The text itself is tested in test_ai_flow.py; here
    # the page's side: what it asks for, and what lands in the clipboard.)
    mini_state = {"ask": True, "ctx": "ok"}
    ctx_asked = []

    def mini_app(route):   # (the window follows what Hevanti says: a lecture is running, and "answer here" is on or off)
        resp = route.fetch()
        d = resp.json()
        d["session"] = {"kind": "live", "done": False, "course": "פיזיקה"}
        d["math"] = dict(d.get("math") or {}, ask=mini_state["ask"], external=bool(mini_state.get("external")))
        route.fulfill(response=resp, body=json.dumps(d))

    def mini_ctx(route):
        body = json.loads(route.request.post_data or "{}")
        ctx_asked.append(body)
        if mini_state["ctx"] == "down":
            return route.fulfill(status=500, content_type="application/json", body="{}")
        route.fulfill(status=200, content_type="application/json", body=json.dumps(
            {"context": f"הקשר מההרצאה ({body.get('minutes') or 5} דקות): [00:01:02] המרצה אמר שהנגזרת היא קצב שינוי\nהשאלה שלי: {body.get('question')}"}))

    reset()
    MODE["stream"] = "quota-min"
    mini = ctx.new_page()
    mini.errs, mini.cmds, mini.asks = [], [], []
    mini.on("pageerror", lambda e: mini.errs.append(str(e)))
    mini.on("request", lambda r: mini.cmds.append(r.post_data) if r.url.endswith("/api/cmd") and r.post_data else None)
    mini.on("request", lambda r: mini.asks.append(r.url) if r.url.endswith("/api/ask") else None)
    mini.route("**/api/app*", mini_app)
    mini.route("**/api/mini_context", mini_ctx)
    mini.goto(url + "/mini")
    mini.evaluate("localStorage.removeItem('bzm.ai')")
    mini.wait_for_selector("textarea")
    mini.wait_for_function("[...document.querySelectorAll('button.here')].some(b => !b.hidden && b.getAttribute('aria-label') === 'שליחה')", timeout=8000)

    def last_alt():
        return "[...document.querySelectorAll('.alt-box')].pop()"

    # a typed question; the quota is used up; the student goes on in ChatGPT
    mini.fill("textarea", "שאלה מהחלון הצף")
    mini.press("textarea", "Enter")
    mini.wait_for_selector(".alt-box", timeout=15000)
    check("floating window: the quota is used up - it offers the AI apps too",
          mini.evaluate(f"[...{last_alt()}.querySelectorAll('.ais button')].map(b => b.textContent)") == ["ChatGPT", "Gemini", "Claude"])
    with mini.expect_popup() as pop:
        mini.click(".alt-box .ais button:has-text('ChatGPT')")
    pop.value.close()
    mini.wait_for_timeout(1200)
    copied = mini.evaluate("navigator.clipboard.readText()")
    check("floating window: the copy asks Hevanti for the question with the last minutes (the question, over the usual minutes)",
          ctx_asked and ctx_asked[-1] == {"question": "שאלה מהחלון הצף", "minutes": 0}, ctx_asked)
    check("floating window: what is copied is the question WITH the lecture's last minutes, not the bare question",
          "[00:01:02] המרצה אמר שהנגזרת היא קצב שינוי" in copied and copied.endswith("השאלה שלי: שאלה מהחלון הצף"), copied)
    check("floating window: it goes away so the AI's window is not opened behind it",
          any('"hide_mini"' in (c or "") for c in mini.cmds), mini.cmds)

    # "what I missed" (7 minutes), the quota again: the copy has those minutes
    reset()
    del ctx_asked[:]
    mini.wait_for_selector("#miss button[data-m='7']", state="visible", timeout=10000)
    mini.evaluate("document.querySelectorAll('.alt-box').forEach(b => b.dataset.old = '1')")   # (a new failure replaces the old block: wait for a new offer)
    mini.click("#miss button[data-m='7']")
    mini.wait_for_function("document.querySelector('.alt-box:not([data-old])')", timeout=15000)
    with mini.expect_popup() as pop:
        mini.evaluate(f"{last_alt()}.querySelector('.ais button:nth-child(2)').click()")
    pop.value.close()
    mini.wait_for_timeout(1200)
    copied = mini.evaluate("navigator.clipboard.readText()")
    check("floating window: 'what I missed' (7): the copy asks for those 7 minutes", ctx_asked and ctx_asked[-1].get("minutes") == 7, ctx_asked)
    check("floating window: ...and what is copied is that text", copied.startswith("הקשר מההרצאה (7 דקות)") and "[00:01:02]" in copied, copied)

    # no key, and copying to another AI turned on in the settings (off by default since 13.12.2026): the copy buttons carry the minutes too
    mini_state["ask"], mini_state["external"] = False, True
    del ctx_asked[:]
    mini.evaluate("pollApp()")
    mini.wait_for_selector("button[data-ai=claude]", state="visible", timeout=10000)
    mini.fill("textarea", "מה זה אינטגרל?")
    asks_before = len(mini.asks)
    with mini.expect_popup() as pop:
        mini.click("button[data-ai=claude]")
    pop.value.close()
    mini.wait_for_timeout(1200)
    copied = mini.evaluate("navigator.clipboard.readText()")
    check("floating window without a key: the copy button also copies the question with the last minutes",
          "[00:01:02]" in copied and copied.endswith("השאלה שלי: מה זה אינטגרל?") and ctx_asked[-1] == {"question": "מה זה אינטגרל?", "minutes": 0}, (copied, ctx_asked))
    check("floating window: copying sends nothing to Gemini or anywhere (no /api/ask for the copy buttons)", len(mini.asks) == asks_before, mini.asks)

    # the same, with nothing made up: the window talks to the real Hevanti (the address, the page's header, the shape of the answer)
    mini.unroute("**/api/mini_context")
    mini.fill("textarea", "שאלה אמיתית")
    with mini.expect_popup() as pop:
        mini.click("button[data-ai=claude]")
    pop.value.close()
    mini.wait_for_timeout(1200)
    copied = mini.evaluate("navigator.clipboard.readText()")
    check("floating window, the real Hevanti: the copy is Hevanti's text (the hint, the question) and not the bare question",
          copied.endswith("השאלה שלי: שאלה אמיתית") and "לענות בעברית" in copied and copied != "שאלה אמיתית", copied)
    mini.route("**/api/mini_context", mini_ctx)

    # Hevanti cannot give the context: the question is still copied (a copy never fails for that)
    mini_state["ctx"] = "down"
    mini.fill("textarea", "שאלה בלי הקשר")
    with mini.expect_popup() as pop:
        mini.click("button[data-ai=gemini]")
    pop.value.close()
    mini.wait_for_timeout(1200)
    check("floating window: if the context cannot be had, the bare question is still copied", mini.evaluate("navigator.clipboard.readText()") == "שאלה בלי הקשר")
    toast_txt = mini.evaluate("document.querySelector('#toast').textContent")
    check("...and the student is told, in words, that only the question was copied (the docs say the lecture comes with it)",
          toast_txt.startswith("לא הצלחתי לצרף את ההרצאה, הועתקה רק השאלה."), toast_txt)
    check("floating window: no script errors", mini.errs == [], mini.errs)

    # ---------------------------------------------------------------- "סיכום ההרצאה" in a saved lecture (24.12.2026)
    lec = os.path.join(L.LIB_DIR, "רשתות", "הרצאה 1")
    os.makedirs(lec)
    with open(os.path.join(lec, "הרצאה 1.txt"), "w", encoding="utf-8") as f:
        f.write("# תמלול הרצאה (עברית) - התחלה 2026-12-20 10:00\n" + "".join(f"[10:00:{i:02d} | +0:00:{i:02d}] משפט {i} על רשתות.\n" for i in range(1, 30)))
    os.makedirs(os.path.join(L.LIB_DIR, "רשתות", "ריקה"))
    with open(os.path.join(L.LIB_DIR, "רשתות", "ריקה", "ריקה.txt"), "w", encoding="utf-8") as f:
        f.write("# תמלול הרצאה (עברית) - התחלה 2026-12-20 12:00\n")
    summ = os.path.join(lec, L.SUMMARY_NAME)
    sp = page()
    asks = []
    sp.on("request", lambda r: asks.append(json.loads(r.post_data)) if r.url.endswith("/api/ask") else None)

    def opened(name):
        sp.evaluate("f => openPast(f)", "רשתות/" + name)
        sp.wait_for_function("n => document.querySelector('#pastTitle').textContent !== 'טוען...' && pastData && pastData.entry.f.endsWith(n)", arg=name, timeout=10000)

    SUM = """() => { const q = s => document.querySelector(s), vis = e => !!e && e.getClientRects().length > 0;
      return {card: vis(q('#pastSum')), go: vis(q('#sumGo')) && q('#sumGo').textContent, warn: vis(q('#sumWarn')) && q('#sumWarn').textContent, late: vis(q('#sumLate')),
        text: q('#sumText').textContent, live: q('#sumLive').textContent, again: q('#sumLive').querySelectorAll('button.again').length, other: q('#sumLive').querySelectorAll('.alt-box').length,
        chat: document.querySelectorAll('#pastAsk .qa').length}; }"""

    def shot(name):
        if os.environ.get("ASK_SHOTS"):
            os.makedirs(os.environ["ASK_SHOTS"], exist_ok=True)
            sp.screenshot(path=os.path.join(os.environ["ASK_SHOTS"], name + ".png"))
    reset()
    del HIT[:]
    opened("הרצאה 1")
    s = sp.evaluate(SUM)
    shot("sum-1-before")
    check("a saved lecture: the summary button, and before any press the warning that the free day's quota can run out",
          s["card"] and s["go"] == "סיכום ההרצאה" and s["warn"] and "המסלול החינמי" in s["warn"].replace("במסלול", "המסלול") and "המכסה היומית עלולה להיגמר" in s["warn"], s)
    sp.wait_for_timeout(1500)
    check("...and opening the page sends nothing", asks == [] and HIT == [], (asks, HIT))
    MODE["stream"] = "slow"
    sp.evaluate("() => { const b = document.querySelector('#sumGo'); b.click(); }")
    sp.wait_for_function("document.querySelector('#sumGo').textContent.includes('עצירה')", timeout=5000)
    sp.wait_for_function("document.querySelector('#sumState').textContent.includes('מסכם')", timeout=5000)
    shot("sum-2-busy")
    sp.wait_for_function("document.querySelector('#sumText').textContent.includes('שלום לכולם')", timeout=15000)
    sp.wait_for_function("document.querySelector('#sumGo').textContent === 'סיכום מחדש'", timeout=5000)
    s = sp.evaluate(SUM)
    check("one press: one request, a whole-lecture task with the transcript in it, and the summary is in its card (not in the conversation)",
          len(asks) == 1 and asks[0]["task"] == "summary" and "משפט 29 על רשתות" in asks[0]["context"] and asks[0]["history"] == [] and s["chat"] == 0 and not s["live"], (len(asks), s))
    for _ in range(50):
        if os.path.isfile(summ):
            break
        time.sleep(0.1)
    check("...kept in the lecture's folder", os.path.isfile(summ) and "שלום לכולם" in open(summ, encoding="utf-8").read())
    sp.evaluate("location.hash = ''")
    opened("הרצאה 1")
    check("...and there when the lecture is opened again", "שלום לכולם" in sp.evaluate(SUM)["text"])
    # two presses one after the other: the second one is not another request
    del asks[:]
    MODE["stream"] = "slow"
    sp.evaluate("() => { const b = document.querySelector('#sumGo'); b.click(); b.click(); }")
    sp.wait_for_function("document.querySelector('#sumGo').textContent === 'סיכום מחדש'", timeout=15000)
    check("a double press does not send twice", len(asks) <= 1, len(asks))
    # the quota is used up: it is said, the old summary stays, and the light model is not asked instead
    reset()
    MODE["stream"] = "quota-day"
    del HIT[:]
    sp.evaluate("document.querySelector('#sumGo').click()")
    sp.wait_for_selector("#sumLive .alt-box", timeout=15000)
    s = sp.evaluate(SUM)
    shot("sum-3-quota")
    check("the quota ran out: said in the card, another AI app is offered, and the summary from before stays",
          "של היום נגמרה" in s["live"] and s["other"] == 1 and "שלום לכולם" in s["text"] and "שלום לכולם" in open(summ, encoding="utf-8").read(), s)
    check("...and the light model was not asked to summarize", HIT and not any("lite" in m for m in HIT), HIT)
    # a cut summary: a button to try again, and the saved one is not replaced
    reset()
    MODE["stream"] = "cut"
    sp.evaluate("document.querySelector('#sumGo').click()")
    sp.wait_for_selector("#sumLive button.again", timeout=15000)
    check("a cut summary: 'try again', and the saved one is not replaced", "שלום לכולם" in open(summ, encoding="utf-8").read() and "שלום לכולם" in sp.evaluate(SUM)["text"])
    reset()
    MODE["stream"] = "ok"
    sp.click("#sumLive button.again")
    sp.wait_for_function("document.querySelector('#sumLive').textContent === '' && !document.querySelector('#sumGo').textContent.includes('עצירה')", timeout=15000)   # (the text is empty also at the start of the run: wait for its end)
    # through a subscription: its name and its limit, not Gemini's quota; sound still waiting to be transcribed is said
    sp.evaluate("""() => { clearInterval(window.__none); app.math = Object.assign({}, app.math, {cli_ok: true, via: 'claude', cli_apps: {claude: {name: 'Claude'}}, ask: true}); app.catchup = {left_s: 120}; drawSumGo(); }""")
    s = sp.evaluate(SUM)
    check("through a subscription the line is about its limit, not about Gemini's quota; and a transcript still being completed is said",
          "Claude" in s["warn"] and "Gemini" not in s["warn"] and s["late"], s)
    sp.evaluate("() => { app.math = Object.assign({}, app.math, {cli_ok: false, ask: false}); drawSumGo(); }")
    s = sp.evaluate(SUM)
    check("no key and no subscription: no button that cannot work, the saved summary is still shown", s["card"] and not s["go"] and not s["warn"], s)
    opened("ריקה")
    check("an empty lecture: nothing to summarize, no card", not sp.evaluate(SUM)["card"])
    check("the lecture page: no script errors", sp.errs == [], sp.errs)

    b.close()

srv.stop()
print()
print("all passed" if not fails else "FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
