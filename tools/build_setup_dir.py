"""The folder Hevanti-Setup.exe installs (installer/hevanti.iss packs it): the app files, Hevanti's own Python
(the official embeddable Python from python.org, with site-packages on) and the icon. The release workflow then
installs the packages into that Python (on a Windows runner) and runs Inno Setup.

  python tools/build_setup_dir.py <python-3.x-embed-amd64.zip> <get-pip.py> <out folder>"""
import os
import re
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {"__pycache__", "python"}
SKIP_EXT = (".sh",)
SKIP_FILES = {"error_log.txt", "hevanti_mac.py", "requirements-mac.txt"}   # (the Mac's own files stay out of the Windows installer)


def policy_text():
    """The privacy policy and the terms of use (PRIVACY.md and TERMS.md, the same files the repository and the website show), as Markdown."""
    parts = []
    for name in ("PRIVACY.md", "TERMS.md"):
        with open(os.path.join(ROOT, name), encoding="utf-8") as f:
            parts.append(f.read().strip())
    return (chr(10) * 2).join(parts) + chr(10)


# a left-to-right piece inside a Hebrew line (English words, "1MB", "(c) 2026 ..."): the installer's text box puts the signs between the
# words of such a piece in the wrong order unless it is marked
LATIN = re.compile(r"\(?[A-Za-z0-9][A-Za-z0-9 .,:/\\@()_+-]*[A-Za-z0-9)]")


def rtf_text(s):
    """Plain text -> RTF (every character that is not plain ASCII as \\uN)."""
    out = []
    for ch in s:
        if ch in "\\{}":
            out.append("\\" + ch)
        elif ord(ch) < 128:
            out.append(ch)
        else:
            u = ch.encode("utf-16-le")
            out += [f"\\u{int.from_bytes(u[i:i + 2], 'little', signed=True)}?" for i in range(0, len(u), 2)]
    return "".join(out)


def rtf_run(s, ltr, whole=False):
    """Text of one line; in a Hebrew line the English pieces (or all of it: a path) are marked as left to right."""
    if ltr:
        return rtf_text(s)
    if whole:
        return "{\\ltrch " + rtf_text("\u202a" + s + "\u202c") + "}"
    out, at = [], 0
    for m in LATIN.finditer(s):
        piece = m.group()
        if not re.search("[A-Za-z]", piece):
            continue
        if piece.count("(") != piece.count(")"):   # a bracket whose pair is outside the piece belongs to the Hebrew line
            piece = piece.strip("()")
        start = s.index(piece, max(at, m.start()))
        out += [rtf_text(s[at:start]), rtf_run(piece, False, True)]
        at = start + len(piece)
    return "".join(out) + rtf_text(s[at:])


def rtf_inline(s, ltr):
    """One line of Markdown -> RTF: **bold**, `code`, [text](address) and <address>, without the signs."""
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (<\2>)", s)
    out = []
    for part in re.split(r"(\*\*.+?\*\*|`[^`]+`|<[^<> ]+>)", s):
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            out.append("{\\b " + rtf_inline(part[2:-2], ltr) + "}")
        elif part[:1] in ("`", "<") and len(part) > 2 and part[-1] in "`>":
            out.append(rtf_run(part[1:-1], ltr, not re.search("[\u0590-\u05ff]", part)))
        else:
            out.append(rtf_run(part, ltr))
    return "".join(out)


def rtf_par(s, ltr, kind=""):
    """One paragraph. kind: "" (text), "h1", "h2", "li" (a list item), "row" (the first cell of a table row, bold)."""
    look = {"h1": "\\sb120\\sa120\\b\\fs28 ", "h2": "\\sb200\\sa60\\b\\fs23 ", "row": "\\sb100\\sa0\\b\\fs19 ", "li": "\\sb0\\sa60\\fs19 "}.get(kind, "\\sb0\\sa80\\fs19 ")
    if kind == "li":
        s = "\u2022 " + s
    return "\\pard" + ("\\ltrpar\\ql" if ltr else "\\rtlpar\\qr") + "\\plain\\f0" + look + rtf_inline(s, ltr) + "\\par\n"


def rtf_doc(pars):
    return "{\\rtf1\\ansi\\ansicpg1255\\uc1\\deff0{\\fonttbl{\\f0\\fnil\\fcharset177 Segoe UI;}}\n" + "".join(pars) + "}\n"


def md_rtf(md):
    """The Markdown of PRIVACY.md and TERMS.md -> RTF. A table becomes a short list (the installer's box is narrow): the first
    cell in bold, the other cells under it. Everything after "In English" is left to right, until the next document."""
    pars, ltr, head = [], False, None
    for line in md.split("\n"):
        line = line.strip()
        if not line.startswith("|"):
            head = None
        if not line or line == "---":
            continue
        m = re.match(r"(#+) (.*)", line)
        if m:
            ltr = m.group(2) == "In English" if len(m.group(1)) > 1 else False
            pars.append(rtf_par(m.group(2), ltr, "h1" if len(m.group(1)) == 1 else "h2"))
        elif line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if head is None:
                head = cells
            elif not re.fullmatch(r"[-:| ]+", line):
                pars.append(rtf_par(cells[0].replace("**", ""), ltr, "row"))
                for name, cell in zip(head[1:], cells[1:]):
                    if cell:
                        pars.append(rtf_par(cell if len(head) == 2 else name + ": " + cell, ltr))
        elif line.startswith("- "):
            pars.append(rtf_par(line[2:], ltr, "li"))
        else:
            pars.append(rtf_par(line, ltr))
    return rtf_doc(pars)


def license_rtf(txt):
    """System/LICENSE.txt -> RTF for the installer: the short Hebrew part first, then the binding English text (left to right), then the rest."""
    english, title, hebrew = re.split(r"\n=+\n", txt.replace("\r\n", "\n"))
    short, rest = hebrew.split("\nרכיבים של צד שלישי\n", 1)

    def pars(body, ltr):
        out, cur, kind = [], "", ""

        def flush():
            if cur:
                out.append(rtf_par(cur, ltr, kind))
        for line in body.split("\n") + [""]:
            s = line.strip()
            if re.fullmatch(r"-{4,}", s):   # the line above it was a heading
                kind = "h2"
                flush()
                cur, kind = "", ""
            elif not s or s.startswith("- "):
                flush()
                cur, kind = (s[2:], "li") if s else ("", "")
            else:
                cur = (cur + " " + s).strip()
        return out
    return rtf_doc([rtf_par("הרישיון בעברית, בקצרה (הנוסח המחייב הוא האנגלי שאחריו)", False, "h1")] + pars(short, False)
                   + pars(english, True) + pars("רכיבים של צד שלישי\n" + rest, False))


# the letter ה of the logo (viewBox 120): the top bar and the right leg are one L (two round-ended bars 15 wide that meet at the
# rounded corner), the left leg is a separate bar. (start, end, colour): white sheet and the soft green.
HE_BARS = [((41.5, 33.5), (78.5, 33.5), (255, 255, 255, 255)), ((78.5, 33.5), (78.5, 66.5), (255, 255, 255, 255)), ((41.5, 57.5), (41.5, 66.5), (220, 235, 223, 255))]


def make_icon(path):
    """The logo (a green bubble with a short tail and a white letter ה) as a Windows .ico, drawn here - no image file in the repo.
    Every size is drawn on its own (8x, then smoothed down) and fills its square, so the taskbar and Start icons stay crisp."""
    from PIL import Image, ImageDraw
    green, cream = (31, 122, 85, 255), (246, 243, 233, 255)

    def draw(S):
        k = 8
        N = S * k
        im = Image.new("RGBA", (N, N), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        u = N * 0.94 / 108   # the mark is 108 x 106 units: fill the square
        ox, oy = N * 0.03 - 6 * u, N * 0.03 + (N * 0.94 - 106 * u) / 2 - 8 * u

        def P(x, y):
            return (ox + x * u, oy + y * u)
        # a thin light outline (3 units, Paper), so the green bubble stays visible on a dark taskbar or tab strip (2.8:1 without it)
        d.rounded_rectangle([P(4.5, 6.5), P(115.5, 95.5)], radius=25.5 * u, fill=cream)
        tail = [P(68, 93), P(92, 93), P(100, 114)]
        d.polygon(tail, fill=cream)
        d.line(tail + [tail[0]], fill=cream, width=int(round(3 * u)), joint="curve")
        d.rounded_rectangle([P(6, 8), P(114, 94)], radius=24 * u, fill=green)
        d.polygon([P(68, 93), P(92, 93), P(100, 114)], fill=green)
        for (x0, y0), (x1, y1), col in HE_BARS:
            d.line([P(x0, y0), P(x1, y1)], fill=col, width=int(round(15 * u)))
            for x, y in ((x0, y0), (x1, y1)):
                d.ellipse((P(x, y)[0] - 7.5 * u, P(x, y)[1] - 7.5 * u, P(x, y)[0] + 7.5 * u, P(x, y)[1] + 7.5 * u), fill=col)
        return im.resize((S, S), Image.LANCZOS)
    sizes = [16, 20, 24, 32, 40, 48, 64, 96, 128, 256]
    frames = [draw(n) for n in sizes]
    frames[-1].save(path, format="ICO", sizes=[(n, n) for n in sizes], append_images=frames[:-1])


def main():
    embed, get_pip, out = sys.argv[1:4]
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(out)
    for item in ("README.txt", "LICENSE", "PRIVACY.md", "TERMS.md"):
        shutil.copy2(os.path.join(ROOT, item), os.path.join(out, item))
    for d, dirs, files in os.walk(os.path.join(ROOT, "System")):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        rel = os.path.relpath(d, ROOT)
        os.makedirs(os.path.join(out, rel), exist_ok=True)
        for f in files:
            if not f.endswith(SKIP_EXT) and f not in SKIP_FILES:
                shutil.copy2(os.path.join(d, f), os.path.join(out, rel, f))
    py = os.path.join(out, "python")
    with zipfile.ZipFile(embed) as z:
        z.extractall(py)
    for f in os.listdir(py):
        if f.endswith("._pth"):   # let it use installed packages (off in the embeddable Python)
            p = os.path.join(py, f)
            with open(p, encoding="ascii") as h:
                body = h.read()
            with open(p, "w", encoding="ascii") as h:
                h.write(body.replace("#import site", "import site"))
    shutil.copy2(get_pip, os.path.join(py, "get-pip.py"))
    make_icon(os.path.join(out, "hevanti.ico"))
    with open(os.path.join(ROOT, "System", "LICENSE.txt"), encoding="utf-8") as f:
        lic = f.read()
    for name, rtf in (("LICENSE.rtf", license_rtf(lic)), ("PRIVACY.rtf", md_rtf(policy_text()))):   # shown by the installer
        with open(os.path.join(out, name), "w", encoding="ascii", newline="\r\n") as f:
            f.write(rtf)
    print("ready:", out)


if __name__ == "__main__":
    main()
