// Hevanti (הבנתי) - the "ask the AI" box, shared by the app, the floating window and the player - (c) 2026 Hevanti. MIT License, see LICENSE.txt
// A course may have a project of its own in each AI (its link is saved on the course page): the buttons then open
// THAT project, on a third of the screen - where the AI already reads the course by itself.
// Three buttons, the same for every AI: a click copies the question together with what was said in the lecture
// and opens that AI's site in a new tab - there one pastes (Ctrl+V) and sends. No account or key passes through
// Hevanti. An AI app that is connected to Hevanti ("חיבור AI" on the home screen) needs no copying at all:
// one asks it straight in its own window, and it reads the lecture by itself.
"use strict";
(function () {
  const AIS = [
    {id: "chatgpt", name: "ChatGPT", url: "https://chatgpt.com/", app: "ChatGPT למחשב"},
    {id: "gemini", name: "Gemini", url: "https://gemini.google.com/app", app: "Gemini (agy)"},
    {id: "claude", name: "Claude", url: "https://claude.ai/new", app: "Claude למחשב"},
  ];
  const KEY = "bzm.ai";
  const css = `
.askp{display:grid;gap:8px}
.askp .head{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}
.askp .head b{font-size:18px}
.askp .head small{color:var(--muted);font-size:13px}
.askp textarea{font:inherit;font-size:15px;color:var(--fg);background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:8px 12px;resize:vertical;min-height:2.9em;width:100%;box-sizing:border-box}
.askp textarea:placeholder-shown{direction:rtl;text-align:right}
.askp textarea:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.askp .ais{display:flex;gap:6px;flex-wrap:wrap}
.askp .ais button{border:1.5px solid var(--accent);background:transparent;color:var(--accent);border-radius:10px;padding:5px 13px;font:inherit;font-size:14px;font-weight:600;cursor:pointer;white-space:nowrap}
.askp .ais button:hover{background:var(--accent-soft)}
.askp .ais button.last{border-width:2px;font-weight:800}   /* the AI used last: a ghost button with a thicker edge and the word, not a second solid green */
.askp .ais button.last::after{content:"· אחרון";font-weight:400;font-size:.82em;margin-inline-start:6px}
.askp .hint{color:var(--muted);font-size:13px;line-height:1.5;margin:0}
.askp .conn{background:var(--accent-soft);color:var(--fg);border-radius:10px;padding:7px 11px;font-size:14px;line-height:1.5;margin:0}
.askp .conn b{color:var(--accent)}
.askp .ais button.here{background:var(--accent);color:var(--accent-ink);border-color:var(--accent);font-weight:800}
.askp .ais button.here.stop{background:transparent;color:var(--accent)}
.askp .ais button.here:not(:disabled):hover{background:var(--accent);filter:brightness(1.07)}
.askp .ais button.here.stop:hover{background:var(--accent-soft);filter:none}
.askp .chips2{display:flex;gap:6px;flex-wrap:wrap}
.askp .chips2 button{border:1px solid var(--line);background:var(--bg);color:var(--fg);border-radius:999px;padding:2px 11px;font:inherit;font-size:13px;cursor:pointer}
.askp .chips2 button:hover{border-color:var(--accent);background:var(--accent-soft)}
.askp .conv{display:grid;gap:8px;align-content:start;max-height:min(55vh,560px);overflow-y:auto}
.askp .conv:empty,.askp [hidden]{display:none!important}
.askp .qa{background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:8px 12px}
.askp .qa .q{font-weight:700;margin:0 0 4px;color:var(--accent);font-size:14px}
.askp .qa .a{line-height:1.65;font-size:calc(15px * var(--tx, 1))}
.askp .qa .a .h{font-weight:800;margin-top:6px}
.askp .qa .a .li{padding-inline-start:6px}
.askp .qa .a .sp{height:.5em}
.askp .qa .a .hr{border-top:1px solid var(--line);margin:8px 0}
.askp .qa.err .a{color:var(--rec)}
.askp .convbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.askp .convbar button{border:0;background:none;color:var(--muted);text-decoration:underline;cursor:pointer;font:inherit;font-size:13px;padding:4px 8px;min-height:28px}
.askp .convbar button:hover{background:var(--sunk);color:var(--fg);border-radius:8px}
.askp .keyrow{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font-size:14px;color:var(--muted)}
.askp .keyrow button{border:1.5px solid var(--accent);background:transparent;color:var(--accent);border-radius:12px;padding:4px 14px;min-height:36px;font:inherit;font-size:14px;font-weight:700;cursor:pointer}
.askp .keyrow button:hover{background:var(--accent-soft)}
.askp .followbar{display:flex;gap:6px;flex-wrap:wrap}
.askp .followbar:not(:has(button:not([hidden]))){display:none}
.askp .more{border:1.5px solid var(--accent);background:transparent;color:var(--accent);border-radius:10px;padding:3px 12px;font:inherit;font-size:14px;font-weight:600;cursor:pointer}
.askp .more:hover{background:var(--accent-soft)}
.askp .again{justify-self:end}
/* the small window: the box to write in has the round send button inside it, at its left (the end of the line in Hebrew) */
.askp .inbox{display:flex;align-items:flex-end;gap:6px;border:1px solid var(--line);border-radius:12px;background:var(--bg);padding:4px 6px 4px 4px}
.askp .inbox:focus-within{outline:2px solid var(--accent);outline-offset:1px}
.askp .inbox textarea{flex:1 1 auto;min-width:0;border:0;outline:0;background:transparent;resize:none;min-height:0;padding:6px 8px;overflow-y:hidden;line-height:1.45}
.askp .inbox button.send{flex:none;width:34px;height:34px;border-radius:50%;padding:0;display:grid;place-items:center;border:1.5px solid var(--accent);background:var(--accent);color:var(--accent-ink);cursor:pointer}
.askp .inbox button.send svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round}
.askp .inbox button.send{transition:box-shadow .12s ease,filter .12s ease,background-color .12s ease}
.askp .inbox button.send:hover:not(:disabled){filter:brightness(1.12);box-shadow:0 0 0 4px var(--accent-soft)}   /* the mouse is on it: a little brighter, with a soft green halo (14.12.2026) */
.askp .inbox button.send:disabled{opacity:.35;cursor:default}
.askp .inbox button.send.stop{background:transparent;color:var(--accent)}
.askp .inbox button.send.stop:hover{filter:none;background:var(--accent-soft)}   /* (the stop square: its own ghost hover) */
.askp .inbox button.send.stop svg{fill:currentColor;stroke:none}
.askp .ais:not(:has(button:not([hidden]))){display:none}
.askp .convwrap{position:relative;display:flex;flex-direction:column;flex:1;min-height:0;container-type:size}   /* (size container: the empty state below shrinks with the free height) */
.askp .convwrap .conv{flex:1 1 auto;min-height:0}
/* a soft fade at the top of the conversation: text that has scrolled up goes out gradually, not cut in the middle of a line (only once it is scrolled) */
.askp .convwrap::before{content:"";position:absolute;top:0;left:0;right:0;height:20px;background:linear-gradient(var(--bg),transparent);pointer-events:none;z-index:2;opacity:0;transition:opacity .15s}
.askp .convwrap.scrolled::before{opacity:1}
/* a thin round scroll bar, no arrows and no track; almost clear until one scrolls or points at the answers */
.askp .convwrap .conv::-webkit-scrollbar{width:4px;background:transparent}
.askp .convwrap .conv::-webkit-scrollbar-track{background:transparent}
.askp .convwrap .conv::-webkit-scrollbar-button{display:none;width:0;height:0}
.askp .convwrap .conv::-webkit-scrollbar-thumb{background:color-mix(in srgb,var(--muted) 18%,transparent);border-radius:4px}
.askp .convwrap.scrolling .conv::-webkit-scrollbar-thumb,.askp .convwrap .conv:hover::-webkit-scrollbar-thumb{background:var(--muted)}
/* the follow-ups sit at the end of the last answer, in the flow under it (never over the text) */
.askp .convwrap .followbar{padding-top:2px}
/* before the first question: what one can ask */
.askp .empty{flex:1;min-height:0;overflow-y:auto;display:flex;flex-direction:column;align-items:center;justify-content:safe center;gap:8px;text-align:center;padding:12px 8px}   /* (min-height:0 and scrolling: a short window never lets the example questions run over the question box - 26.11.2026) */
/* a short window makes everything smaller, but the picture, the line and both example questions stay (nothing is hidden; the area scrolls if it must) */
@container (max-height: 270px){ .askp .empty{gap:5px;padding:6px 8px} .askp .empty svg{width:32px;height:32px} .askp .empty b{font-size:calc(16px * var(--tx, 1))} .askp .empty .ex{gap:6px;margin-top:2px} .askp .empty .ex button{padding:6px 12px} }
@container (max-height: 215px){ .askp .empty{gap:3px;padding:4px 8px} .askp .empty svg{width:24px;height:24px} .askp .empty p{font-size:calc(13px * var(--tx, 1))} .askp .empty .ex{gap:4px} .askp .empty .ex button{padding:4px 10px} }
.askp .empty svg{width:44px;height:44px;fill:none;stroke:var(--accent);stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.askp .empty b{font-size:calc(17px * var(--tx, 1));line-height:1.4}
.askp .empty p{margin:0;color:var(--muted);font-size:calc(14px * var(--tx, 1))}
.askp .empty .ex{display:grid;gap:8px;width:min(260px,100%);margin-top:4px}
.askp .empty .ex button{border:1px solid var(--line);background:var(--surface);color:var(--fg);border-radius:12px;padding:9px 12px;font:inherit;font-size:calc(14px * var(--tx, 1));cursor:pointer}
.askp .empty .ex button:hover{border-color:var(--accent);background:var(--accent-soft)}
.askp .basis{justify-self:end;max-width:96%;font-size:calc(14px * var(--tx, 1));line-height:1.5;color:var(--muted)}
/* a small pill (it read as grey text before, design review): the green of a ghost action, the label size */
.askp .basis .btog{display:inline-flex;align-items:center;gap:5px;border:1px solid var(--line);background:none;color:var(--accent);font:inherit;font-weight:700;cursor:pointer;padding:3px 12px;min-height:30px;border-radius:999px}
.askp .basis .btog:hover{border-color:var(--accent);background:var(--accent-soft)}
.askp .basis .btog:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.askp .basis .btog svg{width:14px;height:14px;fill:none;stroke:currentColor;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round;transition:transform .15s}
.askp .basis .btog[aria-expanded=true] svg{transform:rotate(-90deg)}
.askp .basis .bbody{display:flex;gap:8px;align-items:flex-start;padding:6px 0 0}
.askp .basis .bbody[hidden]{display:none}
.askp .basis img{width:64px;height:42px;object-fit:cover;border-radius:8px;border:1px solid var(--line);flex:none;background:var(--bg)}
.askp .basis .bl{display:grid;gap:6px;min-width:0;flex:1 1 auto}
.askp .basis .bnone{overflow-wrap:anywhere;padding-top:10px}
/* the sources of an answer: a framed card for each line - the time in a frame of its own, then what was said then */
.askp .basis .bsrc{display:flex;align-items:flex-start;gap:9px;width:100%;box-sizing:border-box;text-align:start;margin:0;border:1px solid var(--line);border-radius:12px;background:var(--bg);color:var(--fg);padding:7px 10px;font:inherit;line-height:1.5}
.askp .basis button.bsrc{cursor:pointer}
.askp .basis button.bsrc:hover{border-color:var(--accent)}
.askp .basis button.bsrc:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.askp .basis .btime{flex:none;display:inline-flex;align-items:center;gap:4px;margin-top:1px;padding:1px 8px;border:1px solid var(--line);border-radius:8px;font-family:var(--f-mono,Consolas,"Cascadia Mono",ui-monospace,monospace);font-size:.82em;font-weight:700;line-height:1.6;color:var(--muted);direction:ltr;unicode-bidi:isolate;white-space:nowrap}
.askp .basis button.bsrc .btime{color:var(--accent);border-color:var(--accent);background:var(--accent-soft)}   /* a time that opens the transcript: the green of a link */
.askp .basis button.bsrc:hover .btime{background:var(--accent);color:var(--accent-ink)}
.askp .basis .btxt{min-width:0;overflow-wrap:anywhere;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}
.askp .alt-box{margin-top:6px;display:grid;gap:6px;font-size:14px;line-height:1.5;color:var(--fg)}
.askp .conv{gap:12px;padding-block:4px;grid-template-columns:minmax(0,1fr);overflow-x:hidden}   /* a long line wraps; the window never scrolls sideways */
.askp .qa{display:grid;gap:6px;background:none;border:0;padding:0;grid-template-columns:minmax(0,1fr)}
.askp .qa .q{justify-self:start;max-width:min(88%,34ch);white-space:pre-wrap;overflow-wrap:anywhere;margin:0;padding:7px 13px;border-radius:16px;background:var(--accent-soft);color:var(--fg);font-weight:600;font-size:calc(14.5px * var(--tx, 1));line-height:1.5}
.askp .qa .a{justify-self:end;max-width:96%;min-width:0;overflow-wrap:anywhere;padding:8px 13px;border-radius:16px;background:var(--bg);border:1px solid var(--line)}
.askp{--sk:#74907C;--sk-shine:#DCEBDF}   /* the waiting lines: Board Green Line and the light that crosses them (DESIGN.md) */
html[data-theme="dark"] .askp{--sk:#587562;--sk-shine:#7F9E8B}
@media (prefers-color-scheme: dark){html:not([data-theme="light"]) .askp{--sk:#587562;--sk-shine:#7F9E8B}}
.askp .qa .a.wait{display:grid;gap:9px;padding:14px 13px;width:min(260px,96%);box-sizing:border-box}
.askp .sk{display:block;height:9px;border-radius:999px;background:var(--sk)}
.askp .sk:nth-child(1){width:92%}
.askp .sk:nth-child(2){width:78%}
.askp .sk:nth-child(3){width:55%}
@media (prefers-reduced-motion: no-preference){html:not(.a-still) .askp .sk{background:linear-gradient(90deg,var(--sk) 30%,var(--sk-shine) 50%,var(--sk) 70%) 100% 0/300% 100%;animation:hv-skshine 1.6s linear infinite}}   /* the one loop besides the recording dot: short, quiet, gone with the first text */
@keyframes hv-skshine{from{background-position:100% 0}to{background-position:0 0}}
.askp .qa.err .a{border-color:var(--rec)}
.askp .src,.qalist .src,.sumtext .src{display:inline-flex;align-items:center;gap:4px;border:1px solid var(--line);background:none;padding:0 7px;margin-inline:2px;border-radius:999px;font-family:var(--f-mono,Consolas,"Cascadia Mono",ui-monospace,monospace);font-size:.78em;line-height:1.6;color:var(--muted);direction:ltr;unicode-bidi:isolate;white-space:nowrap;vertical-align:baseline}
.askp .src::before,.qalist .src::before,.sumtext .src::before,.askp .basis .btime::before{content:"";width:.95em;height:.95em;background:currentColor;-webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2.4' stroke-linecap='round'%3E%3Ccircle cx='12' cy='12' r='9'/%3E%3Cpath d='M12 7v5l3 2'/%3E%3C/svg%3E") center/contain no-repeat;mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2.4' stroke-linecap='round'%3E%3Ccircle cx='12' cy='12' r='9'/%3E%3Cpath d='M12 7v5l3 2'/%3E%3C/svg%3E") center/contain no-repeat;flex:none}   /* a drawn clock, not an emoji */
.askp button.src,.qalist button.src,.sumtext button.src{cursor:pointer;color:var(--accent);border-color:var(--accent);background:var(--accent-soft);font-weight:700}   /* a time that can be opened looks like a link; one that cannot is only text */
.askp button.src:hover,.qalist button.src:hover,.sumtext button.src:hover{background:var(--accent);color:var(--accent-ink)}
.askp button.src:focus-visible,.qalist button.src:focus-visible,.sumtext button.src:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.askp .mx{display:inline-block;direction:ltr;unicode-bidi:isolate;vertical-align:baseline}   /* a formula in a line sits on the text's baseline, at the text's size: "= 0" reads on with the sentence, not bigger or lower (10.12.2026) */
.askp .nw,.qalist .nw{white-space:nowrap}   /* a formula and the sign right after it never part (16.12.2026) */
.askp .mx.d{display:block;text-align:center;margin:4px 0;overflow-x:auto;overflow-y:hidden}   /* (10.12.2026: a fraction gave the box a few px of phantom height, so a vertical scrollbar showed beside it and a wheel scrolled the formula out of view) */
.askp .mx.d math{font-size:1.12em}   /* (only a formula on a line of its own is a little larger) */
.askp .mx :is(mi,mn,mo,mtext){font-family:var(--f-body,"Assistant","Segoe UI",sans-serif),"Cambria Math",math}   /* letters, numbers and signs of a formula in the text's font, not the browser's math font: one font for the whole answer (14.12.2026) */
.askp .mx mo:is([fence=true],[stretchy=true],[largeop=true]){font-family:"Cambria Math",math}   /* (brackets that grow, an integral, a sum: they need the math font to stretch; fractions and roots are laid out by it too) */
`;
  // formulas ($...$ inline, $$...$$ on a line of their own) are drawn by KaTeX (MathML: no fonts or style sheet to carry)
  if (!window.katex) { const ks = document.createElement("script"); ks.src = "/katex.js"; ks.async = true; document.head.appendChild(ks); }
  function mathNode(doc, tex, display) {
    const s = doc.createElement("span"); s.className = display ? "mx d" : "mx";
    try {
      if (!window.katex) throw new Error("no katex");
      s.innerHTML = window.katex.renderToString(tex, {output: "mathml", displayMode: display, throwOnError: false});
    } catch (e) { s.textContent = (display ? "$$" : "$") + tex + (display ? "$$" : "$"); }
    return s;
  }
  const MATH_RE = /(\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\(.+?\\\)|\$(?=\S)[^$\n]*?\S\$(?!\d)|\$\S\$(?!\d))/;
  // a short line of text with formulas in it (what was said before a mark): the text as text, every formula drawn inline (never HTML)
  function inlineMath(doc, text) {
    const f = doc.createDocumentFragment();
    String(text || "").split(MATH_RE).forEach((part, i) => {
      if (!part) return;
      if (i % 2 === 0) { f.appendChild(doc.createTextNode(part)); return; }
      const tex = part.replace(/^\$\$|\$\$$/g, "").replace(/^\\[\[(]|\\[\])]$/g, "").replace(/^\$|\$$/g, "");
      f.appendChild(mathNode(doc, tex, false));
    });
    return f;
  }
  // builtin: answers inside Hevanti with the student's free Gemini key (set from Hevanti's state)
  // (the key is a must since 12.12.2026: there is no "paid AI plan" way any more; the copy buttons stay for a used-up quota
  // and for "external AI" in the settings)
  // who: who writes the answers here - "Gemini" with the key, or the subscription's name ("Claude", "ChatGPT") through its CLI (17.12.2026)
  const AI = {connected: {}, apps: {}, courseFn: null, builtin: false, external: false, who: "Gemini"};
  // the default way to ask: inside Hevanti, whenever there is a key and "answer here" is on
  const hereDefault = () => AI.builtin;
  const DEF_Q = "תסביר בפשטות את מה שנאמר בדקות האחרונות";
  // The sources of an answer: a time in square brackets, as in the transcript ("[00:20:44]"). It becomes a chip; where the page can
  // open the transcript at that line (src.go), and the time really is one of those that were sent with the question
  // (src.known), a click goes there. A time the AI made up stays plain text - it is never a link to nowhere.
  // (the AI sometimes puts several times in one pair of brackets, "[12:36:33, 12:40:58]" or "[12:36:33-12:40:58]": each time is its own chip, and no
  // bracket stays in the text)
  const TIME_RE = /(\[\d{1,2}:\d{2}(?::\d{2})?(?:\s*[,;\u05BE\u2013\-]\s*\d{1,2}:\d{2}(?::\d{2})?)*\])/;
  const normT = s => s.split(":").map(x => x.padStart(2, "0")).join(":");
  function timesIn(text) {
    const known = new Set();
    for (const m of String(text || "").matchAll(/\[(\d{1,2}:\d{2}(?::\d{2})?)\]/g)) known.add(normT(m[1]));
    return known;
  }
  function appendRich(doc, p, str, src) {
    for (const piece of str.split(TIME_RE)) {
      const times = /^\[.+\]$/.test(piece) ? piece.match(/\d{1,2}:\d{2}(?::\d{2})?/g) : null;
      if (!times) { if (piece) p.appendChild(doc.createTextNode(piece)); continue; }
      times.forEach((time, i) => {
        if (i) p.appendChild(doc.createTextNode(" "));
        const label = normT(time), ok = !!(src && src.go && (!src.known || src.known.has(label)));
        const b = doc.createElement(ok ? "button" : "span");
        b.className = "src"; b.textContent = label;
        if (ok) { b.type = "button"; b.title = "לפתוח בתמלול ברגע הזה"; b.addEventListener("click", () => src.go(label)); }
        else b.title = "הזמן בתמלול";
        p.appendChild(b);
      });
    }
  }
  // an answer as a few simple blocks: "# heading", "- item", **bold** - always as text (never HTML)
  // Google was busy in the middle of the answer: the server says "\x1d" (trying another model) and then "\x1e" (the answer
  // starts again here). What is shown: the new answer only; while it is coming, the cut one with a short line under it.
  const RETRY_LINE = "השרתים של Gemini עמוסים כרגע. מנסה שוב בדגם אחר…";
  function answerText(raw) {
    raw = raw.split("\x1f")[0].replace(/\x1c/g, "");   // (after "\x1f" at the end: the lines the answer cited, as JSON - see citedOf)
    const at = raw.lastIndexOf("\x1e");
    if (at >= 0) return raw.slice(at + 1).replace(/\x1d/g, "");
    if (raw.endsWith("\x1d")) return raw.slice(0, -1) + "\n\n" + RETRY_LINE;
    return raw.replace(/\x1d/g, "");
  }
  function renderAnswer(doc, box, text, src) {
    box.replaceChildren(); box.classList.remove("wait");   // (the waiting lines go with the first text)
    // the AI sometimes puts several times in one bracket ("[08:48:55, 08:51:07]" or a range "[08:48:55-08:51:07]"): each one becomes its own chip
    text = String(text).replace(/\[(\d{1,2}:\d{2}(?::\d{2})?(?:\s*(?:[,;،]|[-–—]|עד|ו)\s*\d{1,2}:\d{2}(?::\d{2})?)+)\]/g,
      (_, inner) => inner.match(/\d{1,2}:\d{2}(?::\d{2})?/g).map(t => "[" + t + "]").join(" "));
    // a time that the AI put before the full stop of a sentence goes after it: "...נאמר [00:20:44]." -> "...נאמר. [00:20:44]"
    text = text.replace(/((?:[ \t]*\[\d{1,2}:\d{2}(?::\d{2})?\])+)[ \t]*([.!?])(?=\s|$)/g, "$2$1");
    // an answer in the ask box (src.collect): the times leave the text and are kept for "על מה זה מבוסס?" (10.12.2026: the answer reads
    // as plain text; whoever wants the source opens it there)
    if (src && src.collect) {
      src.collect.length = 0;
      text = text.replace(/[ \t]*\[(\d{1,2}:\d{2}(?::\d{2})?)\]/g, (_, t) => { const l = normT(t); if (!src.collect.includes(l)) src.collect.push(l); return "\u0001"; })
        .replace(/[ \t]*\(\s*\u0001[\s\u0001]*\)/g, "").replace(/\u0001/g, "");   // ("... (11:12:25)" leaves no empty brackets)
    }
    text = text.replace(/\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]/g, m => m.replace(/\n+/g, " "));   // a formula over several lines is one
    for (let line of text.split("\n")) {
      const p = doc.createElement("div");
      if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) { p.className = "hr"; p.setAttribute("aria-hidden", "true"); box.appendChild(p); continue; }   // "---" is a thin divider, not text
      if (/^#{1,4}\s/.test(line)) { line = line.replace(/^#{1,4}\s*/, ""); p.className = "h"; }
      else if (/^\s*[-*•]\s+/.test(line)) { line = "• " + line.replace(/^\s*[-*•]\s+/, ""); p.className = "li"; }
      if (!line.trim()) p.className = "sp";
      // the direction comes from the words, not from a formula or a time at the start ("• $y$ - פונקציה" is a Hebrew line):
      // dir=auto would take the first letter it meets, the x of the formula, and lay the line out left to right
      const words = line.replace(new RegExp(MATH_RE.source, "g"), " ").replace(new RegExp(TIME_RE.source, "g"), " ");
      const first = /[A-Za-zÀ-ɏ֐-׿؀-ۿ]/.exec(words);
      p.dir = !first ? "auto" : /[֐-׿؀-ۿ]/.test(first[0]) ? "rtl" : "ltr";
      // Hevanti's own "⚠ ..." line is always Hebrew, even when its first word is "Gemini" ("⚠ Gemini הפסיק באמצע...")
      if (/^⚠ /.test(line)) { p.dir = "rtl"; p.className = "warn"; }
      // **bold** may hold a formula ("**the constant ($C$):**"): the bold is followed across the formula, so a pair of ** is
      // never shown as text. An odd one out (no partner on the line) stays as it is.
      const segs = line.split(MATH_RE);
      let stars = 0;
      segs.forEach((seg, i) => { if (i % 2 === 0) stars += (seg.match(/\*\*/g) || []).length; });
      let left = stars - stars % 2, cur = p;
      segs.forEach((seg, i) => {
        if (i % 2 === 1) {
          const dm = /^\$\$([\s\S]+)\$\$$/.exec(seg) || /^\\\[([\s\S]+)\\\]$/.exec(seg);
          const im = !dm && (/^\$(\S|\S[^$\n]*?\S)\$$/.exec(seg) || /^\\\((.+)\\\)$/.exec(seg));
          if (dm) { cur.appendChild(mathNode(doc, dm[1].trim(), line.trim() === seg.trim())); return; }
          if (im) {
            // a full stop, comma or bracket right after a formula stays glued to it: a line may break before the formula but never
            // between it and the sign, so the "." never starts a line of its own (16.12.2026, the floating window)
            const node = mathNode(doc, im[1].trim(), false), tail = segs[i + 1] && /^[.,;:!?)\]…"'”’»]+/.exec(segs[i + 1]);
            if (tail) {
              segs[i + 1] = segs[i + 1].slice(tail[0].length);
              const w = doc.createElement("span"); w.className = "nw"; w.append(node, doc.createTextNode(tail[0]));
              cur.appendChild(w);
            } else cur.appendChild(node);
            return;
          }
        }
        for (const part of seg.split(/(\*\*)/)) {
          if (part === "**" && left > 0) { left--; cur = cur === p ? p.appendChild(doc.createElement("b")) : p; continue; }
          if (part) appendRich(doc, cur, part.replace(/(^|[\s(])\*([^*\s][^*]*?)\*(?=$|[\s.,:;!?)])/g, "$1$2"), src);   // *italic* -> plain
        }
      });
      box.appendChild(p);
    }
    // the gist: a short first line of plain text (no heading, list or warning) is marked; the floating window shows it bold (design review)
    const first = [...box.children].find(x => x.className !== "sp");
    if (first && !first.className && first.textContent.trim().length <= 140) first.classList.add("lead");
  }   // apps: the AI apps installed on this computer (from Hevanti)
  // the project links of the course the page is about now: {claude: "https://claude.ai/project/...", ...}
  async function courseLinks() {
    const c = AI.courseFn && AI.courseFn();
    if (!c) return {};
    try {
      const r = await fetch("/api/course?c=" + encodeURIComponent(c), {cache: "no-store", signal: AbortSignal.timeout(3000)});
      if (!r.ok) return {};
      const d = await r.json();
      return (d.ai && d.ai.links) || {};
    } catch (e) { return {}; }
  }
  // Ask Hevanti (the local server) to open the installed app - the browser itself cannot start programs
  async function openApp(a) {
    try {
      const r = await fetch("/api/cmd", {method: "POST", headers: {"Content-Type": "application/json", "X-BZM": "1"},
        body: JSON.stringify({action: "open_ai_app", app: a.id}), signal: AbortSignal.timeout(4000)}).then(r => r.json());
      return !!r.ok;
    } catch (e) { return false; }
  }
  function setApps(info) { AI.apps = info || {}; }
  const boxes = [];
  const aiWins = {}, aiUrls = {};   // the small window opened for each AI - reused, so the conversation there goes on
  // Open the AI's site in a window on a third of the screen (not a tab), so the lecture stays in view.
  // If that window is still open, only bring it forward: navigating it would start a new chat - unless another
  // course's project is wanted now.
  function openAi(a, from, url) {
    url = url || a.url;
    const old = aiWins[a.id];
    if (old && !old.closed) {
      if (aiUrls[a.id] !== url) { try { old.location.href = url; aiUrls[a.id] = url; } catch (e) {} }
      try { old.focus(); } catch (e) {}
      return {w: old, reused: aiUrls[a.id] === url && url === a.url};
    }
    const S = (from || window).screen || window.screen;
    // a third of the screen, full height, at the side: the lecture keeps the other two thirds
    const width = Math.max(420, Math.round((S.availWidth || 1440) / 3)), height = Math.max(400, (S.availHeight || 860) - 8);
    const feats = `popup=yes,width=${width},height=${height},left=${S.availLeft || 0},top=${S.availTop || 0}`;
    let w = null;
    // from the main page first; a click inside the floating window may only allow its own window.open
    for (const src of from && from !== window ? [window, from] : [window]) {
      try { w = src.open(url, "hevanti-" + a.id, feats); } catch (e) { w = null; }
      if (w) break;
    }
    if (w) { try { w.opener = null; } catch (e) {} aiWins[a.id] = w; aiUrls[a.id] = url; }
    return {w, reused: false};
  }
  function getLast() { try { return localStorage.getItem(KEY) || ""; } catch (e) { return ""; } }
  function setLast(id) { try { localStorage.setItem(KEY, id); } catch (e) {} }
  async function copyText(t, win) {
    const W = win || window;
    try { await W.navigator.clipboard.writeText(t); return true; }
    catch (e) {
      const d = W.document, ta = d.createElement("textarea"); ta.value = t; ta.style.position = "fixed"; ta.style.opacity = "0";
      d.body.appendChild(ta); ta.select(); let ok = false;
      try { ok = d.execCommand("copy"); } catch (e2) {}
      ta.remove(); return ok;
    }
  }
  // the AI apps connected to Hevanti: {claude: true, chatgpt: false, gemini: false}
  function setConnected(info) {
    AI.connected = info || {};
    for (const b of boxes) b();
  }
  function connectedNames() { return AIS.filter(a => AI.connected[a.id]).map(a => a.app); }
  function addCss(doc) {
    if (!doc.getElementById("askp-css")) {
      const st = doc.createElement("style"); st.id = "askp-css"; st.textContent = css; doc.head.appendChild(st);
    }
  }
  // opts: copyContext(question, minutes) -> the text to copy, when it is not context(question) (the small window); context(question) -> the text for an AI site; toast(text); hasImage() -> true when there is a
  //       screenshot/slide the person may want to add; win: the window the box lives in (the floating window);
  //       onSource(label) -> open the transcript at the line with that time label (the sources in an answer)
  function mount(box, opts) {
    const doc = box.ownerDocument || document;
    addCss(doc);
    box.classList.add("askp");
    box.replaceChildren();
    const mk = (tag, cls, text) => { const e = doc.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
    const head = mk("div", "head");
    head.append(mk("b", "", opts.title || "שאלה ל-AI"), mk("small", "", opts.sub || "עם מה שנאמר בהרצאה"));
    const conn = mk("p", "conn"); conn.hidden = true;
    const ta = mk("textarea"); ta.rows = opts.compact ? 1 : (opts.rows || 2); ta.dir = "auto"; ta.autocomplete = "off";   // (no list of earlier entries under the box; Edge's text prediction is off for the whole page: writingsuggestions="false" on <html>)
    ta.placeholder = opts.placeholder || "מה לא ברור?";
    ta.setAttribute("aria-label", "השאלה");
    const row = mk("div", "ais"); row.setAttribute("role", "group"); row.setAttribute("aria-label", "לאן לשלוח");
    const COPY_HINT = "הלחיצה מעתיקה את השאלה עם מה שנאמר ופותחת את האפליקציה (אם היא מותקנת) או את האתר בשליש המסך - שם Ctrl+V ושליחה.";
    const hint = mk("p", "hint", COPY_HINT);
    // the small window with no key: one line and one button to get it (the way is in the window, not in a paragraph)
    const keyrow = mk("div", "keyrow"); keyrow.hidden = true;
    const keyBtn = mk("button", "", "חיבור לתשובות (בערך דקה)"); keyBtn.type = "button";
    keyBtn.addEventListener("click", () => {   // the app: its settings, on the key tab; the small window: its own way (it opens the app there)
      if (opts.onKey) opts.onKey(); else if (typeof window.openSettings === "function") window.openSettings("key");
    });
    keyrow.append(mk("span", "", "כדי לקבל תשובות צריך לחבר מפתח או מנוי."), keyBtn);
    const buttons = {};
    // ---- the answer inside Hevanti (built-in, free Gemini key) ----
    const here = mk("button", "here", "תשובה כאן"); here.type = "button";
    const SEND_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 12H5M11 6l-6 6 6 6"/></svg>';   // (an arrow to the left: the way a line of Hebrew goes)
    const STOP_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>';
    const hereTitle = () => AI.who + " עונה כאן, בתוך הבנתי, עם מה שנאמר" + (opts.hasImage ? " והשקף שעל המסך" : "") + ". Enter לשליחה, Shift+Enter לשורה חדשה";
    here.title = hereTitle();
    const chips = mk("div", "chips2"); chips.setAttribute("role", "group"); chips.setAttribute("aria-label", "שאלות מוכנות");
    for (const c of opts.chips || ["תסביר בפשטות את מה שנאמר עכשיו", "תן דוגמה", "מה כתוב בשקף?", "למה זה חשוב?"]) {
      const b = mk("button", "", c); b.type = "button";
      b.addEventListener("click", () => { if (hereDefault()) askHere(c); else { ta.value = c; syncTa(); ta.focus(); } });
      chips.appendChild(b);
    }
    // (a screen reader must not read the answer in pieces while it streams: the answer is not a live region; one short message says when it is ready - audit #38)
    const conv = mk("div", "conv");
    const convWrap = opts.compact ? mk("div", "convwrap") : null;   // the small window: the conversation, its soft fade and the empty state in one frame
    let emptyBox = null;
    function updEmpty() { if (emptyBox) emptyBox.hidden = !AI.builtin || conv.children.length > 0; }
    const ready = mk("div", ""); ready.setAttribute("role", "status"); ready.setAttribute("aria-live", "polite");
    ready.style.cssText = "position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap";
    function sayReady(text) { ready.textContent = ""; setTimeout(() => { ready.textContent = text; }, 60); }
    const convbar = mk("div", "convbar"); convbar.hidden = true;
    const newBtn = mk("button", "", "שיחה חדשה"); newBtn.type = "button";
    newBtn.title = "Gemini שוכח את השאלות הקודמות בתיבה הזו (התשובות נשמרות בתיקיית ההרצאה)";
    // "עוד פרטים": asks the AI to go deeper on its last answer (the instructions say that this means exactly that); the answer
    // itself no longer ends with an offer written as text
    const moreBtn = mk("button", "more", "עוד פרטים"); moreBtn.type = "button"; moreBtn.hidden = true;
    moreBtn.title = "הרחבה של התשובה האחרונה";
    moreBtn.addEventListener("click", () => askHere("עוד פרטים"));
    const exBtn = mk("button", "more", "תן דוגמה"); exBtn.type = "button"; exBtn.hidden = true;
    exBtn.title = "דוגמה להסבר האחרון";
    exBtn.addEventListener("click", () => askHere("תן דוגמה"));
    const follow2 = mk("div", "followbar"); follow2.append(moreBtn, exBtn);   // above the box to write in: a next step for the last answer (the small window: at the end of the last answer, inside the conversation)
    function resetChat() { if (ctl) { try { ctl.abort(); } catch (e) {} } hist.length = 0; conv.replaceChildren(); convbar.hidden = true; updMore(); if (convWrap) convWrap.classList.remove("scrolled"); updEmpty(); }   // (also called from outside: a new lecture or course must not carry the old answers into "more details")
    newBtn.addEventListener("click", resetChat);
    convbar.append(newBtn);
    if (!opts.compact) convbar.append(mk("span", "hint", "התשובות נשמרות בתיקיית ההרצאה, ב\"שאלות ותשובות.md\"."));
    const hist = [];
    let busy = false, ctl = null, typing = false;   // typing: a question was begun (and its picture asked for)
    function updMore() { moreBtn.hidden = exBtn.hidden = busy || !hist.length; }
    function setBusy(on) {
      busy = on; here.classList.toggle("stop", on); updMore();
      if (opts.compact) {   // the round button is the stop button while the answer comes
        here.innerHTML = on ? STOP_SVG : SEND_SVG;
        here.title = on ? "עצירה" : "שליחה (Enter)"; here.setAttribute("aria-label", on ? "עצירה" : "שליחה");
        syncTa();
      } else here.textContent = on ? "■ עצירה" : "תשובה כאן";
    }
    // the small window: the box is one line, grows to 4 lines while one writes and then scrolls; the send button is live only with text (or as stop)
    function syncTa() {
      if (!opts.compact) return;
      here.disabled = !busy && !ta.value.trim();
      if (!ta.offsetWidth) return;   // (not shown yet: a box of no width would measure the placeholder as many lines; the observer below measures again when it appears)
      ta.style.height = "auto";
      const cs = getComputedStyle(ta), lh = parseFloat(cs.lineHeight) || 1.45 * parseFloat(cs.fontSize) || 24;
      const pad = (parseFloat(cs.paddingTop) || 0) + (parseFloat(cs.paddingBottom) || 0), maxH = Math.round(lh * 4 + pad);
      const need = ta.value ? ta.scrollHeight : Math.round(lh + pad);   // (an empty box is one line, whatever its placeholder needs)
      ta.style.height = Math.min(need, maxH) + "px";
      ta.style.overflowY = need > maxH + 1 ? "auto" : "hidden";
    }
    // The free quota is used up: the same question, with what was said, goes on in the student's own AI app
    // (the last one used first) - a click copies it and opens that AI, like the three buttons above.
    function offerElsewhere(qa, q, extra, wait) {
      const when = wait >= 600 ? "המכסה החינמית של היום נגמרה." : wait ? "המכסה החינמית נגמרה לרגע (עוד כ-" + wait + " שניות)." : "";
      const bx = mk("div", "alt-box"), rw = mk("div", "ais"), last = getLast();
      bx.append(mk("span", "", (when ? when + " " : "") + "להמשיך עכשיו באפליקציית AI אחרת, עם אותה שאלה ואותו הקשר:"));
      for (const a of [...AIS].sort((x, y) => (y.id === last) - (x.id === last))) {
        const b = mk("button", a.id === last ? "last" : "", a.name); b.type = "button";
        b.addEventListener("click", () => sendQ(a, q, extra));
        rw.appendChild(b);
      }
      bx.appendChild(rw); qa.appendChild(bx);
    }
    // "What it is based on": under the answer, a small picture of the slide that was sent and the transcript lines with their times.
    // The lines are the ones the answer cited (its times left the text, see renderAnswer), each with what was said then, and only
    // those: lines guessed from the question's words put the lecture under "מה השעה עכשיו?" (10.12.2026).
    // A time is never shown unless its line was sent: a time the AI made up is dropped.
    let basisN = 0;
    function citedOf(raw) {   // the server's list of the lines the answer cited, at the end of the stream after "\x1f"
      const k = raw.indexOf("\x1f");
      try { const v = k >= 0 ? JSON.parse(raw.slice(k + 1)) : []; return Array.isArray(v) ? v.filter(l => l && l.t && l.x) : []; } catch (e) { return []; }
    }
    // (10.12.2026) An answer from general knowledge (it starts "מהידע הכללי (לא מההרצאה):", GENERAL_MARK in live_transcribe.py) gets
    // no basis at all, and an answer that cites no line and does not speak of the slide (e.g. "מה השעה?") gets none either:
    // the slide and the last lines under it made such an answer look as if it came from the lecture.
    const isGeneral = text => /^[\s*_#>"«]*מהידע הכללי/.test(String(text || ""));
    const SLIDE_WORDS = /שקופית|שקף|מצגת|הלוח|על הלוח|בלוח/;
    // an answer about the lecture (it starts from the source, as the instructions say: "המרצה הסביר...", "בהרצאה נאמר...",
    // "במצגת הופיע...") keeps the slide that was sent even when it cited no time; "מה השעה?" does not get it
    const FROM_LECTURE = /^[\s*_#>"«]*(המרצה|בהרצאה|במצגת|בשקופית|על הלוח|בלוח)/;
    function addBasis(qa, body, src, cited, text) {
      if (isGeneral(text)) return;
      const lines = (cited || []).slice(0, 6);
      let url = body.img ? "/shot?p=" + encodeURIComponent(body.img) : (body.n && body.where === "rec" ? "/shots/" + encodeURIComponent(body.n) : "");
      if (!lines.length && !SLIDE_WORDS.test(String(text || "")) && !FROM_LECTURE.test(String(text || ""))) url = "";
      if (!url && !lines.length) return;
      // hidden until the student opens it: a button with a small arrow ("על מה זה מבוסס ›"), a click opens it and another closes it
      const bx = mk("div", "basis"), bl = mk("div", "bl"), body2 = mk("div", "bbody"), tog = mk("button", "btog", "על מה זה מבוסס?");
      tog.type = "button"; tog.setAttribute("aria-expanded", "false"); body2.hidden = true;
      body2.id = "basis" + (++basisN); tog.setAttribute("aria-controls", body2.id);
      tog.insertAdjacentHTML("beforeend", '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg>');
      tog.addEventListener("click", () => { const open = body2.hidden; body2.hidden = !open; tog.setAttribute("aria-expanded", String(open)); });
      if (url) { const im = doc.createElement("img"); im.src = url; im.alt = "השקף שהתשובה מתבססת עליה"; im.loading = "lazy"; im.addEventListener("error", () => im.remove()); body2.appendChild(im); }
      // each line is a framed card: the time in its own frame (a clock, left to right) and what was said then (its own direction);
      // where the page can open the transcript, the whole card is a button that goes to that line
      for (const l of lines) {
        const t = normT(String(l.t)), go = !!(src && src.go && (!src.known || src.known.has(t)));
        const row = mk(go ? "button" : "div", "bsrc"), tm = mk("span", "btime", t), tx = mk("span", "btxt", String(l.x));
        tm.dir = "ltr"; tx.dir = "auto"; row.append(tm, tx); bl.appendChild(row);
        if (go) { row.type = "button"; row.title = "לפתוח בתמלול ברגע הזה"; row.addEventListener("click", () => src.go(t)); }
      }
      if (!lines.length) bl.appendChild(mk("span", "bnone", "השקף שעל המסך"));
      body2.appendChild(bl); bx.append(tog, body2); qa.appendChild(bx);
    }
    // the question got no answer, or a cut one: one press asks the same question again (24.12.2026: it had to be typed again)
    function offerAgain(qa, q, extra) {
      const b = mk("button", "more again", "נסו שוב"); b.type = "button"; b.title = "שולח שוב את אותה שאלה";
      b.addEventListener("click", () => {
        if (busy) { opts.toast("עוד עונה על השאלה הקודמת."); return; }
        qa.remove(); askHere(q, extra);
      });
      qa.appendChild(b);
    }
    // ask Gemini through Hevanti; the answer appears here as it is written
    async function askHere(q, extra) {
      extra = extra || {};
      if (busy) { opts.toast("עוד עונה על השאלה הקודמת."); return; }
      typing = false;   // (the next question's first key takes a picture again)
      q = String(q || "").trim();
      const shown = extra.title || q || "תסביר בפשטות את מה שנאמר עכשיו";
      let context = "";
      try { context = extra.context ? await extra.context() : await opts.context(q || "תסביר בפשטות את מה שנאמר בדקות האחרונות"); }
      catch (e) { context = q; }
      // the sources in the answer: clickable only where the page can open the transcript, and only for times that were sent
      const known = timesIn(context), src = {go: opts.onSource || null, known: known.size ? known : null};
      if (!extra.task) src.collect = [];   // (a whole-lecture task keeps its times in the text: there they are the way around it)
      // a question that got no answer is not kept: asked again, the same error stood twice in the small window, one above the other
      // (no-GPU laptop test, 17.12.2026). Its text is only "Gemini did not answer": nothing of the conversation is lost.
      for (const old of conv.querySelectorAll(".qa.err")) old.remove();
      if (!extra.into) follow2.hidden = false;
      const qa = mk("div", "qa"), ae = mk("div", "a wait"), qe = mk("p", "q", shown); qe.dir = "auto"; qa.append(qe, ae);   // dir=auto: a question in English keeps its "?" at the end
      for (let i = 0; i < 3; i++) { const l = mk("span", "sk"); l.setAttribute("aria-hidden", "true"); ae.appendChild(l); }   // the waiting look: three quiet lines (the screen reader gets the word "חושב" from the status line below)
      sayReady("חושב");
      if (extra.into) extra.into.replaceChildren(qa);   // (the lecture's summary: written in its own card, not in the conversation)
      else { conv.appendChild(qa); if (opts.compact) conv.appendChild(follow2); updEmpty(); convbar.hidden = !!opts.compact; }   // (the small window: "שיחה חדשה" is in its ⋯ menu, not under the box)
      // the small window shows the newest question at the top (read the answer from its start; scroll for the rest)
      const follow = () => { if (extra.into) return; if (opts.compact) conv.scrollTop = qa.offsetTop - conv.offsetTop - 4; else conv.scrollTop = conv.scrollHeight; };
      follow();
      const val = f => { try { return (f && f()) || ""; } catch (e) { return ""; } };
      const body = {context, question: shown, history: extra.into ? [] : hist.slice(-6), task: extra.task || "", minutes: extra.minutes || 0,
        where: val(opts.where), f: val(opts.lecture), img: val(opts.image), n: val(opts.shotName), at: val(opts.at)};
      setBusy(true); ctl = new AbortController(); if (extra.onBusy) extra.onBusy(true);
      let text = "", firstChunk = false;
      try {
        const r = await fetch("/api/ask", {method: "POST", headers: {"Content-Type": "application/json", "X-BZM": "1"},
          body: JSON.stringify(body), signal: ctl.signal});
        if (!r.ok || !r.body) {
          let d = {}; try { d = await r.json(); } catch (x) {}
          const er = new Error(d.error || "לא הצלחתי לקבל תשובה."); er.quota = !!d.quota; er.wait = d.wait || 0; er.again = !!d.again; throw er;
        }
        if (r.headers.get("X-BZM-Img") === "0") { body.img = ""; body.n = ""; }   // (the slide was not sent - nothing clear in it: not shown as a source)
        const rd = r.body.getReader(), dec = new TextDecoder();
        let raw = "";
        for (;;) {
          const {done, value} = await rd.read(); if (done) break;
          raw += dec.decode(value, {stream: true}); text = answerText(raw); renderAnswer(doc, ae, text, src); if (!opts.compact || !firstChunk) follow(); firstChunk = true;   // (the small window: once, so the question stays at the top of the pane and the answer reads from its start)
        }
        raw += dec.decode(); text = answerText(raw); renderAnswer(doc, ae, text || "(לא התקבלה תשובה)", src);
        if (text && !text.includes("\n\n⚠ ") && !extra.task) addBasis(qa, body, src, citedOf(raw), text);
        if (opts.compact) follow();
        if (text && !text.includes("\n\n⚠ ")) { if (!extra.into) hist.push({q: shown, a: text}); if (extra.onDone) extra.onDone(text); }
        sayReady(text ? "התשובה מוכנה" : "לא התקבלה תשובה");
        if (!text || raw.includes("\x1c")) { offerAgain(qa, q, extra); if (opts.compact) follow(); }   // ("\x1c": the server says that asking again may help)
      } catch (e) {
        if (e.name === "AbortError") renderAnswer(doc, ae, (text ? text + "\n" : "") + "(נעצר)", src);
        else {
          qa.classList.add("err"); ae.classList.remove("wait"); ae.textContent = e.message || "לא הצלחתי לקבל תשובה."; sayReady(ae.textContent);
          if (!extra.into) follow2.hidden = true;   // ("עוד פרטים" / "תן דוגמה" under a failure read as if they were about it: they are about the answer before it)
          if (e.quota) offerElsewhere(qa, q || DEF_Q, extra, e.wait);   // the free quota is used up
          else if (e.again !== false) offerAgain(qa, q, extra);   // (not after "no key" and the like; undefined: the connection to Hevanti broke)
        }
      } finally { setBusy(false); ctl = null; if (extra.onBusy) extra.onBusy(false); if (opts.compact) { try { ta.focus(); } catch (e) {} } }
    }
    here.addEventListener("click", () => {
      if (busy) { if (ctl) ctl.abort(); return; }
      const q = ta.value.trim(); ta.value = ""; syncTa(); askHere(q);
    });
    function refresh() {
      here.hidden = !AI.builtin; updEmpty();
      if (!opts.compact) here.title = hereTitle();   // (the floating window's round button is just "שליחה (Enter)")
      // no key: the answers come from Gemini with the key (Roei, 13.12.2026), so the box says to paste one; copying the question to another
      // AI is only for a used-up quota, or for a student who turned on "external AI" in the settings (off by default)
      const noKey = !AI.builtin, shut = noKey && !AI.external;
      const lone = !!(opts.compact && noKey && AI.external);   // the small window, no key, copying chosen in the settings
      keyrow.hidden = !noKey;
      (inbox || ta).hidden = shut;
      ta.placeholder = lone ? "כותבים שאלה ובוחרים לאן להעתיק" : shut ? "" : (opts.placeholder || "מה לא ברור?");
      hint.textContent = lone ? "הלחיצה מעתיקה את השאלה עם מה שנאמר ופותחת את ה-AI. שם Ctrl+V ושליחה."
        : shut ? ""
        : !AI.builtin ? "כדי לקבל תשובה כאן, בתוך הבנתי: בהגדרות ← מפתח (בערך דקה). עד אז אפשר להעתיק את השאלה ל-AI אחר. " + COPY_HINT
        : hereDefault() ? "\"תשובה כאן\": " + AI.who + " עונה בתוך הבנתי, עם מה שנאמר" + (opts.hasImage ? " והשקף" : "") + (AI.external ? ". הכפתורים האחרים מעתיקים את השאלה ל-AI אחר." : ".")
        : COPY_HINT + ' "תשובה כאן" עונה במכסה החינמית.';
      const names = connectedNames();
      conn.hidden = !names.length || opts.noConnHint || !AI.external;
      conn.replaceChildren();
      if (names.length) {
        conn.append(mk("b", "", names.join(" ו-") + (names.length > 1 ? " מחוברים" : " מחובר") + " להבנתי: "),
          "אפשר פשוט לשאול " + (names.length > 1 ? "אותם" : "אותו") + " בחלון " + (names.length > 1 ? "שלהם" : "שלו") +
          " (למשל \"" + (opts.example || "מה הוא אמר עכשיו?") + "\"), בלי להעתיק.");
      }
      const l = getLast();
      for (const a of AIS) { buttons[a.id].classList.toggle("last", a.id === l); buttons[a.id].hidden = !AI.external; }   // the answer is inside Hevanti; copying only when chosen
      hint.hidden = !hint.textContent;
      chips.hidden = shut;   // (the ready questions need somewhere to go)
      if (opts.compact) {   // the small window: only "תשובה כאן" (the other buttons only with no key and copying chosen in the settings)
        for (const a of AIS) buttons[a.id].hidden = AI.builtin || !AI.external;
        chips.hidden = true; hint.hidden = AI.builtin || !hint.textContent;
      }
    }
    boxes.push(refresh);
    // The small window stays on top of everything, so the AI that was just opened would open behind it:
    // the small window goes away (its button comes back) and the AI's window stays.
    function leaveMini() {
      if (!opts.compact) return;
      fetch("/api/cmd", {method: "POST", headers: {"Content-Type": "application/json", "X-BZM": "1"},
        body: JSON.stringify({action: "hide_mini"})}).catch(() => {});   // at once, as soon as the question is copied: the AI that opens after it is not behind the window
    }
    async function sendQ(a, q, extra) {   // true when the question was copied (and the AI opened)
      return sendQ0(a, q, extra);
    }
    async function sendQ0(a, q, extra) {
      let text = "";
      // (may read the slides' text first). The small window does not keep the lecture: copyContext asks Hevanti for the question
      // with the last minutes - the same text the lecture page copies. Nothing is sent anywhere; it is only copied.
      let bare = "";   // said in the message when only the question could be copied (the lecture could not be attached)
      const linksP = courseLinks();   // (asked at the same time as the context: one wait, not two)
      try {
        text = extra && extra.context ? await extra.context()
          : opts.copyContext ? await opts.copyContext(q, extra && extra.minutes || 0) : await opts.context(q);
      } catch (e) { text = q; bare = "לא הצלחתי לצרף את ההרצאה, הועתקה רק השאלה. "; }
      const ok = await copyText(text, opts.win);
      if (!ok) { opts.toast("לא הצלחתי להעתיק. נסו שוב."); return false; }
      setLast(a.id); refresh();
      leaveMini();   // (the copy is done: the small window goes away now, not after the AI opened - the AI opens on its own, in front)
      // (not the "noopener" feature: with it window.open always returns null, and a blocked popup looks the same)
      const img = opts.hasImage && opts.hasImage() ? " צריך גם את המסך? \"העתקת " + (opts.imageName || "צילום המסך") + "\" והדביקו שוב." : "";
      // the course's own project when it has one; else the app when it is installed, otherwise the website
      const link = (await linksP)[a.id] || "";
      const appFirst = AI.apps[a.id] && (!link || (a.id === "claude" && AI.connected.claude));
      if (link && !appFirst) {
        const {w} = openAi(a, opts.win, link);
        opts.toast(bare + (w === null ? "הועתק. פתחו את הפרויקט של הקורס ב-" + a.name + " והדביקו (Ctrl+V)."
          : "נפתח הפרויקט של הקורס ב-" + a.name + " בשליש המסך. השאלה הועתקה (Ctrl+V), או פשוט לשאול שם."));
        return true;
      }
      if (appFirst && await openApp(a)) {
        opts.toast(bare + "הועתק ונפתחה האפליקציה של " + a.name + ". הדביקו (Ctrl+V) ושלחו." +
          (AI.connected[a.id] ? " היא מחוברת להבנתי, אז אפשר גם פשוט לשאול שם" + (link ? ", בפרויקט של הקורס." : ".") : "") + img);
        return true;
      }
      const {w, reused} = openAi(a, opts.win);
      opts.toast(bare + (w === null ? "הועתק. פתחו את " + a.name + " והדביקו (Ctrl+V)."
        : reused ? "הועתק. הדביקו (Ctrl+V) בחלון של " + a.name + " - השיחה שם ממשיכה."
        : "הועתק ונפתח " + a.name + " בשליש המסך. הדביקו (Ctrl+V) ושלחו.") + img);
      return true;
    }
    async function send(a) { const q = ta.value.trim(); if (await sendQ(a, q)) { ta.value = ""; syncTa(); typing = false; } }
    for (const a of AIS) {
      const bt = mk("button", "", a.name); bt.type = "button"; bt.dataset.ai = a.id;
      bt.title = "מעתיק את השאלה עם ההקשר ופותח את " + a.name + " (האפליקציה אם היא מותקנת, אחרת האתר)";
      bt.addEventListener("click", () => send(a));
      buttons[a.id] = bt; row.appendChild(bt);
    }
    // The first key of a question: Hevanti keeps a picture of the screen of this moment (a live lecture) - the slide the
    // question is about may not have been saved yet, or the lecturer may move on while one types.
    ta.addEventListener("input", () => {
      syncTa();
      if (!ta.value.trim()) { typing = false; return; }
      if (typing) return;
      typing = true;
      fetch("/api/cmd", {method: "POST", headers: {"Content-Type": "application/json", "X-BZM": "1"},
        body: JSON.stringify({action: "snap_question"})}).catch(() => {});
    });
    ta.addEventListener("keydown", e => {
      // Enter sends (Shift+Enter is a new line); Ctrl+Enter sends too
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        if (!AI.builtin && !AI.external) return;   // (no key and no copying: nothing to send to)
        if (hereDefault()) { if (busy) return; const q = ta.value.trim(); ta.value = ""; syncTa(); askHere(q); }
        else send(AIS.find(a => a.id === getLast()) || AIS[0]);
      }
    });
    let inbox = null;
    if (opts.compact) {   // the small window: the send button is inside the writing box, not a row of its own
      inbox = mk("div", "inbox"); here.classList.add("send"); here.innerHTML = SEND_SVG; here.title = "שליחה (Enter)"; here.setAttribute("aria-label", "שליחה"); here.disabled = true;
      inbox.append(ta, here);
      // before the first question: a small question mark, what this box is for, and two questions to press (a press asks exactly as if typed and Enter)
      emptyBox = mk("div", "empty"); emptyBox.setAttribute("role", "group"); emptyBox.setAttribute("aria-label", "שאלות לדוגמה");
      emptyBox.insertAdjacentHTML("afterbegin", '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 16.5H10.3L6.5 20v-3.5H6a2.5 2.5 0 0 1-2.5-2.5V6A2.5 2.5 0 0 1 6 3.5h11.5A2.5 2.5 0 0 1 20 6v3.5"/><path d="M7.6 8h8.8M7.6 11.6h5.4"/><path d="M16.3 14.2a1.9 1.9 0 1 1 2.7 1.7c-.6.3-.9.7-.9 1.3M18.1 20.2v.1"/></svg>');
      const exs = mk("div", "ex");
      for (const c of opts.emptyChips || ["מה הנושא המרכזי עד עכשיו?", "תסביר שוב את מה שנאמר עכשיו"]) {
        const b = mk("button", "", c); b.type = "button"; b.addEventListener("click", () => askHere(c)); exs.appendChild(b);
      }
      emptyBox.append(mk("b", "", "אפשר לשאול כל דבר על מה שנאמר בהרצאה"), mk("p", "", "או לבחור שאלה:"), exs);
      convWrap.append(conv, emptyBox);
      let scT = 0;
      conv.addEventListener("scroll", () => {   // the fade shows once the text is scrolled; the thin bar shows while one scrolls
        convWrap.classList.toggle("scrolled", conv.scrollTop > 2); convWrap.classList.add("scrolling");
        clearTimeout(scT); scT = setTimeout(() => convWrap.classList.remove("scrolling"), 900);
      });
    } else row.prepend(here);
    refresh();
    // like a chat: the conversation first (it grows downward), the box to write in under it
    if (opts.noHead) head.hidden = true;   // (design 3: a box inside a fold whose title already says it does not repeat the title)
    box.append(head, conn, convWrap || conv, ready, ...(opts.compact ? [inbox] : [follow2, ta]), keyrow, row, convbar, chips, hint);
    if (opts.compact) {
      syncTa(); updEmpty();
      if (window.ResizeObserver) { let lastW = 0; new ResizeObserver(() => { if (ta.offsetWidth !== lastW) { lastW = ta.offsetWidth; syncTa(); } }).observe(ta); }   // (the box is hidden until a lecture runs, and its width changes with the window)
    }
    // a question made ready (a button of the page): for the built-in answer straight away, otherwise written in the box
    function ask(q, extra) { if (hereDefault()) askHere(q, extra); else { ta.value = q; syncTa(); ta.focus(); } }
    return {focus: () => ta.focus(), textarea: ta, refresh, askHere, ask, builtin: hereDefault, reset: resetChat, stop: () => { if (ctl) ctl.abort(); }, hasChat: () => conv.children.length > 0};   // (hasChat: a question was asked in this box and the conversation was not reset: the small window's menu offers "שיחה חדשה" then)
  }
  // open an AI for the course page's "פתיחה בשליש": the course's project link, the connected app, or the site
  async function openFor(id, link) {
    const a = AIS.find(x => x.id === id);
    if (!a) return;
    if (AI.apps[id] && (!link || (id === "claude" && AI.connected.claude)) && await openApp(a)) return;
    openAi(a, window, link || a.url);
  }
  function setCourseFn(fn) { AI.courseFn = fn; }
  function setExternal(on) {
    on = !!on;
    if (on !== AI.external) { AI.external = on; for (const b of boxes) b(); }
  }
  function setBuiltin(on) {
    on = !!on;
    if (on !== AI.builtin) { AI.builtin = on; for (const b of boxes) b(); }
  }
  // the page passes Hevanti's math state: through a subscription its name, else Gemini (the key)
  function setWho(math) {
    const m = math || {}, app = m.cli_ok && (m.cli_apps || {})[m.via];
    const who = (app && app.name) || "Gemini";
    if (who !== AI.who) { AI.who = who; for (const b of boxes) b(); }
  }
  // Stopping a lecture: one rule for the app and the small window. "cancel" = still loading (nothing recorded: cancel at once, no question);
  // "short" = stopped within quick_stop_s seconds of the start of the transcript (almost empty: ask whether to delete it); "normal" = save.
  // The number comes from the server (QUICK_STOP_S in live_transcribe.py), measured from ready_at (the start of recording, not of loading the model).
  function stopKind(s, now) {
    if (!s || s.kind !== "live") return {kind: "normal"};
    if (!s.ready) return {kind: "cancel"};
    const secs = s.ready_at ? (now || Date.now() / 1000) - s.ready_at : 1e9;
    return secs <= (s.quick_stop_s || 10) ? {kind: "short", secs} : {kind: "normal", secs};
  }
  window.BZMAsk = {stopKind, render: renderAnswer, answerText, inlineMath, mount, AIS, copyText, setConnected, setApps, addCss, openFor, setCourseFn, setBuiltin, setExternal, setWho};
})();
