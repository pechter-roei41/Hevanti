"""בדיקת איחור בתמלול חי: הרצאה אחת של חצי שעה, שורה בכל דקה (איחור, עבודה, מעבד, זיכרון), דילוגים, זמן העצירה והשמירה, וסיכום.

One live run on this computer with Hevanti's normal settings, and a line for every minute: the lag, how hard Whisper works (r: seconds of
work for each second of lecture), the CPU load and speed, the memory. At the end: the sound Hevanti skipped because it fell too far behind,
the time from "stop" to "saved", and a plain verdict (keeps up or not, and what a 90-minute lecture would lose). It runs a separate copy of
Hevanti (its own data folder: the student's library and settings are never touched). The lecture either plays from a file through the
speakers, or plays in a browser (no file: it says when to start it). Run it with run-lag-test.bat.

  python lag_run.py [file or "-" for a browser] [minutes=30]
  LAGTEST_COMPARE=1: the old comparison, short pieces against long ones (two runs, LAGTEST_COOL_S rest between them)
  LAGTEST_ONLY=old|new: one run of that comparison"""
import ctypes
import datetime
import json
import os
import shutil
import statistics
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.join(os.path.dirname(os.path.dirname(HERE)), "System", "Program")
MODELS = os.environ.get("BZM_MODEL_DIR") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "Hevanti", "models")
URL = "http://127.0.0.1:8765"
NOW = (("now", "ההגדרות הרגילות של הבנתי", {}),)
RUNS = (("old", "קטעים קצרים (10 עד 18 שניות, כמו קודם)", {"LT_CPU_MIN_CHUNK_S": "10", "LT_CPU_MAX_CHUNK_S": "18"}),
        ("new", "קטעים ארוכים (20 עד 28 שניות, החדשים)", {}))

PLAY_PS1 = r"""Add-Type -AssemblyName presentationCore
$p = New-Object System.Windows.Media.MediaPlayer
$p.Open([uri]$args[0])
$t0 = Get-Date
while (-not $p.NaturalDuration.HasTimeSpan -and ((Get-Date) - $t0).TotalSeconds -lt 15) { Start-Sleep -Milliseconds 200 }
$dur = 0; if ($p.NaturalDuration.HasTimeSpan) { $dur = $p.NaturalDuration.TimeSpan.TotalSeconds }
$start = [double]$args[2]; $len = [double]$args[1]
if ($dur -gt 0 -and $start + $len -gt $dur) { $start = [Math]::Max(0, $dur - $len - 5) }
$p.Position = [TimeSpan]::FromSeconds($start); $p.Volume = 0.7; $p.Play()
$end = (Get-Date).AddSeconds($len)
while ((Get-Date) -lt $end) { Start-Sleep -Milliseconds 300 }
$p.Stop()
"""


class FT(ctypes.Structure):
    _fields_ = [("l", ctypes.c_uint32), ("h", ctypes.c_uint32)]


def cpu_times():
    i, k, u = FT(), FT(), FT()
    ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
    f = lambda x: (x.h << 32) | x.l
    return f(i), f(k) + f(u)   # (idle, all): the kernel time already holds the idle time


def cpu_speed():
    """The speed of the processor as a share of its base speed (above 100 = faster than base, below = slowed by heat or the power limit)."""
    try:
        out = subprocess.run(["typeperf", r"\Processor Information(_Total)\% Processor Performance", "-sc", "1"], capture_output=True, text=True, timeout=15).stdout
        for line in out.splitlines():
            parts = [p.strip().strip('"') for p in line.split('","')]
            if len(parts) == 2:
                try:
                    return round(float(parts[1].strip('"')))
                except ValueError:
                    pass
    except Exception:
        pass
    return None


class MEM(ctypes.Structure):
    _fields_ = [("len", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [(n, ctypes.c_uint64) for n in ("tp", "ap", "tf", "af", "tv", "av", "ae")]


class PMC(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_uint32), ("faults", ctypes.c_uint32)] + [(n, ctypes.c_size_t) for n in ("peak", "ws", "a", "b", "c", "d", "pf", "pfpeak")]


def memory_percent():
    """The computer's memory in use, % (Task Manager's "Memory")."""
    m = MEM()
    m.len = ctypes.sizeof(MEM)
    return m.load if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) else None


def process_mb(pid):
    """How much memory Hevanti's own process holds now, MB (its working set)."""
    h = ctypes.windll.kernel32.OpenProcess(0x1000 | 0x0010, False, pid)   # (query limited information | read)
    if not h:
        return None
    try:
        c = PMC()
        c.cb = ctypes.sizeof(PMC)
        return round(c.ws / 2 ** 20) if ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(c), c.cb) else None
    finally:
        ctypes.windll.kernel32.CloseHandle(h)


def skipped_seconds(data_dir):
    """(in the middle, at the stop): what Hevanti wrote into the transcript about sound it never transcribed. In the middle, "[דילגתי על N
    שניות: התמלול מאחר מדי]": it fell too far behind and dropped the oldest waiting sound. At the stop, "[דילגתי על N שניות אחרונות: ...]":
    the last seconds it had not reached yet, left out so the lecture is saved at once (silence counts there too)."""
    import re
    found, tail = [], []
    for root, _, names in os.walk(data_dir):
        for n in names:
            if n.endswith(".txt"):
                try:
                    with open(os.path.join(root, n), encoding="utf-8", errors="replace") as f:
                        text = f.read()
                    found += [int(m) for m in re.findall(r"\[דילגתי על (\d+) שניות:", text)]
                    tail += [int(m) for m in re.findall(r"\[דילגתי על (\d+) שניות אחרונות", text)]
                except OSError:
                    pass
    return found, tail


def close_leftovers(folder):
    """The test copy's own Edge (the floating window's profile lives in its folder) is not a child of it, so taskkill /T misses it:
    end every process whose command line names this run's folder, and nothing else."""
    ps = ("$f = '" + folder.replace("'", "''") + "'; Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and "
          "$_.CommandLine.Contains($f) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
    for _ in range(3):   # (Edge may start a helper while it closes: look again)
        try:
            subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=60)
        except Exception:
            pass
        time.sleep(1)


def get(path):
    return json.load(urllib.request.urlopen(urllib.request.Request(URL + path), timeout=10))


def post(path, data):
    r = urllib.request.Request(URL + path, data=json.dumps(data).encode(), headers={"X-BZM": "1", "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=20))


def live():
    try:
        return get("/api/live")
    except Exception:
        return {}


def say(text):
    print(text, flush=True)


def video_seconds(path):
    try:
        import av
        with av.open(path) as c:
            return c.duration / 1_000_000 if c.duration else 0
    except Exception:
        return 0


def one_run(label, title, extra_env, video, minutes, out_dir, player_ps1):
    data = os.path.join(out_dir, "data-" + label)
    local = os.path.join(out_dir, "local-" + label)
    shutil.rmtree(data, ignore_errors=True)
    shutil.rmtree(local, ignore_errors=True)
    os.makedirs(data)
    os.makedirs(local)
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", BZM_DATA_DIR=data, LOCALAPPDATA=local, BZM_MODEL_DIR=MODELS,
               BZM_NO_BROWSER="1", BZM_NO_TOKEN="1", LT_SCREENS="0")
    for k in ("LT_CPU_THREADS", "LT_CPU_MIN_CHUNK_S", "LT_CPU_MAX_CHUNK_S", "LT_QUICK_DRAFT"):
        env.pop(k, None)
    env.update(extra_env)
    say(f"\n=== {title} ===")
    srv = subprocess.Popen([sys.executable, os.path.join(PROG, "live_transcribe.py"), "--app"], cwd=PROG, env=env,
                           stdout=open(os.path.join(out_dir, f"server-{label}.log"), "w", encoding="utf-8"), stderr=subprocess.STDOUT)
    player = None
    rows = []
    try:
        for _ in range(90):
            try:
                get("/api/app")
                break
            except Exception:
                time.sleep(1)
        else:
            say("הבנתי לא עלתה. הבדיקה נעצרת.")
            return None
        post("/api/cmd", {"action": "start_live", "lang": "he", "course": "בדיקת איחור"})
        say("טוען את מודל התמלול...")
        for _ in range(300):
            if not live().get("none", True):
                break
            time.sleep(1)
        time.sleep(45)   # the quick draft takes a short while to get ready: the lecture starts when it is
        length = minutes * 60
        if os.environ.get("LAGTEST_EXTERNAL"):   # the lecture plays somewhere else (a browser): say when to start it, and wait until its sound arrives
            with open(os.path.join(out_dir, "ready-" + label), "w") as f:
                f.write("ready")
            say("מוכן לקול: להתחיל את ההרצאה עכשיו.")
            for _ in range(180):
                if (live().get("pending") or 0) > 0 or live().get("total"):
                    break
                time.sleep(1)
            else:
                say("לא הגיע קול להבנתי. לבדוק שההרצאה מתנגנת ושהרמקולים לא מושתקים.")
                return None
        for attempt in (1, 2) if not os.environ.get("LAGTEST_EXTERNAL") else ():
            player = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", player_ps1, video, str(length + 30), "60"])
            for _ in range(40):
                if (live().get("pending") or 0) > 0 or live().get("total"):
                    break
                time.sleep(1)
            else:
                subprocess.run(["taskkill", "/PID", str(player.pid), "/T", "/F"], capture_output=True)
                player = None
                continue
            break
        if player is None and not os.environ.get("LAGTEST_EXTERNAL"):
            say("לא הגיע קול להבנתי. לבדוק שהרמקולים לא מושתקים ושההרצאה מתנגנת, ולנסות שוב.")
            return None
        say(f"ההרצאה מתנגנת. הבדיקה נמשכת {minutes} דקות. אפשר להמשיך לעבוד, אבל עדיף לא להכביד על המחשב.")
        t_start = time.time()
        i0, t0 = cpu_times()
        for minute in range(1, minutes + 1):
            while time.time() - t_start < minute * 60:
                time.sleep(1)
            i1, t1 = cpu_times()
            cpu = round(100 * (1 - (i1 - i0) / max(1, t1 - t0)))
            i0, t0 = i1, t1
            st = live()
            row = {"minute": minute, "lag": st.get("lag"), "lag_show": st.get("lag_show"), "pending": st.get("pending"), "load": st.get("load"),
                   "lines": st.get("total"), "cpu": cpu, "speed": cpu_speed(), "mem": memory_percent(), "mb": process_mb(srv.pid)}
            rows.append(row)
            lag = "?" if row["lag"] is None else f"{row['lag']:.0f}"
            load = "?" if row["load"] is None else f"{row['load']:.2f}" + (" - עומד בקצב" if row["load"] <= 1 else " - לא עומד בקצב בדקה הזאת")
            say(f"  דקה {minute:2d}: איחור {lag} שניות, עבודה {load}, מעבד {cpu}%, מהירות המעבד {row['speed']}%, "
                f"זיכרון {row['mem']}% (הבנתי {row['mb']}MB)")
            if minute == 3 and not (row["lines"] or 0):
                say("אחרי 3 דקות אין תמלול בכלל. כנראה הקול מושתק. הבדיקה נעצרת.")
                return None
        say("עוצר ושומר את ההרצאה (כמו לחיצה על \"עצירת הקלטה\")...")
        t_stop, stop_s = time.time(), None
        post("/api/cmd", {"action": "stop"})
        while time.time() - t_stop < 300:
            try:
                ses = get("/api/app").get("session") or {}
            except Exception:
                ses = {}
            if ses.get("saved") or ses.get("done"):
                stop_s = round(time.time() - t_stop, 1)
                break
            time.sleep(0.5)
        rows[-1]["stop_s"] = stop_s
        rows[-1]["skipped"], rows[-1]["tail"] = skipped_seconds(data)
        say(f"  נשמרה אחרי {stop_s} שניות" if stop_s is not None else "  לא נשמרה תוך 5 דקות")
        return rows
    finally:
        for p in (player, srv):
            if p is not None:
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
        close_leftovers(local)
        time.sleep(3)


def slope(rows):
    """How many seconds the lag grows each minute (least squares over the minutes; the first 3 minutes left out: the start is uneven)."""
    pts = [(r["minute"], r["lag"]) for r in rows if r["lag"] is not None and r["minute"] > 3]
    if len(pts) < 3:
        return None
    mx, my = statistics.mean(p[0] for p in pts), statistics.mean(p[1] for p in pts)
    den = sum((x - mx) ** 2 for x, _ in pts)
    return sum((x - mx) * (y - my) for x, y in pts) / den if den else 0.0


def loss_in_90_min(r):
    """Minutes of a 90-minute lecture never transcribed at this r: the queue (about 300 s of sound) fills after 300/(r-1) s, then keeps
    about the last 60 s, so every 240/(r-1) s after that about 240 s more are dropped (AudioQueue in live_transcribe.py)."""
    if r <= 1:
        return 0
    t, lost = 300 / (r - 1), 0
    while round(t) < 90 * 60:   # (a drop due right as the lecture ends does not happen)
        lost += 4
        t += 240 / (r - 1)
    return lost


def summarize(label, title, rows, planned=None):
    lags = [r["lag"] for r in rows if r["lag"] is not None]
    loads = [r["load"] for r in rows if r["load"]]
    speeds = [r["speed"] for r in rows if r["speed"]]
    mems = [r["mem"] for r in rows if r.get("mem") is not None]
    mbs = [r["mb"] for r in rows if r.get("mb") is not None]
    cpus = [r["cpu"] for r in rows if r.get("cpu") is not None]
    if not lags:
        return f"{title}\n  אין נתוני איחור (התמלול לא התחיל?)", 0
    late = sum(1 for r in rows if r["lag"] is not None and r["lag_show"] and r["lag"] > r["lag_show"])
    first, last = lags[: max(1, len(lags) // 4)], lags[-max(1, len(lags) // 4):]
    trend = statistics.mean(last) - statistics.mean(first)
    grow = slope(rows)
    r_trend = 1 + grow / 60 if grow is not None and grow > 1 else None   # (a flat lag says only r <= 1: then r is Whisper's own measure)
    r_work = statistics.median(loads) if loads else None
    skips = rows[-1].get("skipped") or []
    stop_s = rows[-1].get("stop_s")
    lines = [f"{title}",
             f"  איחור: ממוצע {statistics.mean(lags):.0f} שניות, הכי גבוה {max(lags):.0f}",
             f"  ברבע הראשון {statistics.mean(first):.0f} שניות, ברבע האחרון {statistics.mean(last):.0f} שניות: " +
             ("האיחור עולה" if trend > 3 else "האיחור יורד" if trend < -3 else "האיחור יציב"),
             (f"  r (שניות עבודה לכל שנייה של הרצאה, מתחת ל-1 עומד בקצב): חציוני {r_work:.2f}" if r_work is not None else "  r: אין נתון") +
             (f"; לפי שינוי האיחור {r_trend:.2f}" if r_trend is not None else ""),
             f"  \"מאחר\" היה מופיע בחלון הצף ב-{late} מתוך {len(rows)} דקות",
             f"  דילוגים באמצע ההרצאה: {len(skips)}" + (f" (על {sum(skips)} שניות שלא תומללו)" if skips else ""),
             f"  בעצירה לא תומללו {sum(rows[-1].get('tail') or [])} שניות אחרונות" if rows[-1].get("tail") else "  בעצירה: הכול תומלל",
             f"  מעבד: ממוצע {statistics.mean(cpus):.0f}%, הכי גבוה {max(cpus)}%" if cpus else "  מעבד: אין נתון",
             f"  זיכרון המחשב: הכי גבוה {max(mems)}%; הבנתי עצמה: הכי גבוה {max(mbs)}MB" if mems and mbs else "  זיכרון: אין נתון",
             f"  עצירה ושמירה: {stop_s} שניות" if stop_s is not None else "  עצירה ושמירה: לא נשמרה תוך 5 דקות"]
    if speeds:
        lines.append(f"  מהירות המעבד: בדקה הראשונה {speeds[0]}%, בסוף {speeds[-1]}%, הנמוכה ביותר {min(speeds)}%")
    r = max(x for x in (r_work, r_trend) if x is not None) if (r_work is not None or r_trend is not None) else None
    loss = loss_in_90_min(r) if r is not None else 0
    if skips or loss or trend > 30:
        verdict = "לא עומד בקצב"
        if loss:
            verdict += f": בהרצאה של 90 דקות היו הולכות לאיבוד כ-{loss} דקות"
    elif r is not None and r > 1.0:   # (just over 1: the lag grows slowly, but a 90-minute lecture loses nothing - it used to say "לא עומד בקצב: 0 דקות")
        verdict = f"על הגבול: r {r:.2f}, האיחור גדל לאט, אבל בהרצאה של 90 דקות לא היה הולך לאיבוד כלום"
    elif r is not None and r > 0.8:
        verdict = "עומד בקצב, אבל בלי הרבה מרווח (r בין 0.8 ל-1)"
    else:
        verdict = "עומד בקצב"
    if planned and len(rows) < planned:
        verdict += f" (הבדיקה נקטעה אחרי {len(rows)} מתוך {planned} דקות: מסקנה חלקית)"
    lines.append("  השורה התחתונה: " + verdict)
    if stop_s is not None and stop_s > 15:
        lines.append("  העצירה ארכה יותר מ-15 שניות (סף ההפצה ב-real-lecture-test.md)")
    return "\n".join(lines), statistics.mean(lags)


def main():
    video = sys.argv[1].strip('"') if len(sys.argv) > 1 else input(
        "לגרור לכאן קובץ הרצאה בעברית (וידאו או שמע, לפחות 35 דקות) ולהקיש Enter,\n"
        "או רק Enter כדי לנגן את ההרצאה בעצמך בדפדפן (הבדיקה תגיד מתי להתחיל): ").strip().strip('"')
    video = video.lstrip("\ufeff").strip().strip('"')   # (a line piped in from PowerShell starts with a BOM: "הקובץ לא נמצא", 17.12.2026)
    if video in ("", "-"):
        os.environ["LAGTEST_EXTERNAL"] = "1"
    minutes = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    cool = int(os.environ.get("LAGTEST_COOL_S") or 300)
    if not os.path.isfile(video) and not os.environ.get("LAGTEST_EXTERNAL"):
        sys.exit("הקובץ לא נמצא: " + video)
    try:
        get("/api/app")
        sys.exit("הבנתי פתוחה עכשיו. לסגור אותה (גם את החלון השחור) ולהריץ שוב.")
    except SystemExit:
        raise
    except Exception:
        pass
    dur = 0 if os.environ.get("LAGTEST_EXTERNAL") else video_seconds(video)
    if dur and dur < minutes * 60 + 90:
        say(f"שימו לב: ההקלטה קצרה ({dur / 60:.0f} דקות), ובדיקה של {minutes} דקות צריכה יותר. הבדיקה תתנגן מהסוף ותיעצר כשההקלטה נגמרת.")
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M") + (("_" + os.environ["LAGTEST_ONLY"]) if os.environ.get("LAGTEST_ONLY") else "")
    out_dir = os.path.join(HERE, "results", stamp)
    os.makedirs(out_dir, exist_ok=True)
    ps1 = os.path.join(out_dir, "play.ps1")
    with open(ps1, "w", encoding="utf-8-sig") as f:
        f.write(PLAY_PS1)
    say("מוודא שאין עוד משהו כבד פתוח... לסגור דפדפנים ותוכנות אחרות ככל האפשר. המחשב צריך להיות מחובר לחשמל.")
    results, summary = {}, [f"בדיקת איחור בתמלול חי, {stamp}", (f"קובץ: {os.path.basename(video)}" if not os.environ.get("LAGTEST_EXTERNAL") else "ההרצאה התנגנה בדפדפן") + f", {minutes} דקות", ""]
    only = os.environ.get("LAGTEST_ONLY")   # "old" or "new": a single run of the comparison
    runs = RUNS if os.environ.get("LAGTEST_COMPARE") or only else NOW
    for n, (label, title, extra) in enumerate(r for r in runs if only in (None, "", r[0])):
        rows = one_run(label, title, extra, video, minutes, out_dir, ps1)
        if not rows:
            summary.append(f"{title}: הריצה לא הושלמה")
            break
        results[label] = rows
        with open(os.path.join(out_dir, f"{label}.csv"), "w", encoding="utf-8-sig") as f:
            f.write("minute,lag_s,lag_show_s,pending_s,work_per_second,lines,cpu_percent,cpu_speed_percent,memory_percent,hevanti_mb\n")
            for r in rows:
                f.write(",".join(str(r.get(k)) for k in ("minute", "lag", "lag_show", "pending", "load", "lines", "cpu", "speed", "mem", "mb")) + "\n")
        text, _ = summarize(label, title, rows, minutes)
        summary += [text, ""]
        if n == 0 and cool and len(runs) > 1 and not only:
            say(f"\nמנוחה של {cool // 60} דקות, כדי שהמעבד יתקרר לפני הריצה השנייה...")
            time.sleep(cool)
    if len(results) == 2:
        a = statistics.mean(r["lag"] for r in results["old"] if r["lag"] is not None)
        b = statistics.mean(r["lag"] for r in results["new"] if r["lag"] is not None)
        summary.append(f"סיכום: איחור ממוצע {a:.0f} שניות בקטעים הקצרים, {b:.0f} שניות בקטעים הארוכים.")
    path = os.path.join(out_dir, "summary.txt")
    with open(path, "w", encoding="utf-8-sig") as f:
        f.write("\n".join(summary) + "\n")
    say("\n" + "\n".join(summary))
    say(f"\nהתוצאות נשמרו ב: {out_dir}")
    say("לשלוח לקלוד את הקובץ summary.txt ואת קובצי ה-csv שבתיקייה.")


if __name__ == "__main__":
    main()
