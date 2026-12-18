"""The lag test's own words (tools/lag-test/lag_run.py): the verdict, a cut run, a BOM in a piped path (no-GPU laptop test, 17.12.2026).
PYTHONUTF8=1 python tools/test_lag_run.py"""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "lag-test"))
import lag_run as T  # noqa: E402

fails = []


def check(name, ok, got=None):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  (got: {got})"))
    if not ok:
        fails.append(name)


def rows(lags, load=0.5, minutes=None):
    out = [{"minute": i + 1, "lag": x, "lag_show": 30, "load": load, "cpu": 60, "speed": 100, "mem": 60, "mb": 1200}
           for i, x in enumerate(lags)]
    out[-1].update(stop_s=10.0, skipped=[], tail=[])
    return out


text, _ = T.summarize("now", "t", rows([12, 14, 13, 15, 14, 13, 12, 14, 15, 13]))
check("a steady lag with r 0.5 keeps up", "השורה התחתונה: עומד בקצב" in text, text)
check("r slightly over 1 loses nothing in 90 minutes", T.loss_in_90_min(1.03) == 0)
text, _ = T.summarize("now", "t", rows([12, 13, 14, 15, 16, 17, 18, 19, 20, 21], load=1.03))
check("r just over 1 is 'on the edge', never 'לא עומד בקצב: 0 דקות'", "על הגבול" in text and "כ-0 דקות" not in text, text)
text, _ = T.summarize("now", "t", rows([12, 13, 14, 15], load=1.5))
check("a real loss still says 'לא עומד בקצב' with the minutes", "לא עומד בקצב: בהרצאה של 90 דקות" in text, text)
text, _ = T.summarize("now", "t", rows([12, 14, 13, 15, 14]), planned=30)
check("a cut run says it is partial", "נקטעה אחרי 5 מתוך 30 דקות" in text, text)
src = open(T.__file__, encoding="utf-8").read()
check("the per-minute line says 'keeps up' only when it does", '" - עומד בקצב" if row["load"] <= 1' in src and "(מתחת ל-1 עומד בקצב), מעבד" not in src)
check("a path piped from PowerShell loses its BOM", 'lstrip("\\ufeff")' in src)

print()
print("all passed" if not fails else "FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
