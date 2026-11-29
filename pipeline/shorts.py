#!/usr/bin/env python3
"""Vertical Shorts / TikToks (1080x1920) cut from the finished episode, captions burned in.
usage: shorts.py <episode_dir> <out_dir> [--from-long] [--platform youtube]
episode.META["shorts"] = [{"id": "s1", "lines": [first, last], "hook": "TEXT<br>[GREEN WORD]"}]  (1-indexed, inclusive)

LENGTH RULE (owner, Nov 2026): every vertical cut is 62–110 s, so it qualifies for TikTok's Creator Rewards (> 1 min)
and is still a YouTube Short (≤ 3 min). If the chosen lines run shorter than 62 s, the cut is extended line by line
(following lines first, then preceding ones) until it reaches 62 s; it never stops mid-sentence.

--platform youtube (owner rules 2026-11-06, 2026-11-14): YouTube Shorts y1–y3 of 20–30 s from episode.META["yshorts"]
(same layout; the hook text is on screen from the first frame; CTA "THE FULL FILE IS ON OUR CHANNEL"). Default (TikTok) unchanged.

Layout (owner 2026-11-29 "fix the Shorts", qa_gate picture >= 55%; TikTok + Shorts safe zones: nothing important below
y≈1500 or in the right 130 px): brand stamp + hook in the band above (y 0-380) · the picture FILLS a 1080x1180 window at
y 380-1560 (tools/cinema/vertical.py: 16:9 centre-cropped, slow push-in; never the 16:9 band over a blurred copy again) ·
word-group captions over the lower picture at y 1400 (outlined) · CTA at y 1470.
Sources: default = video_raw.mp4 + overlay.ass + mix.wav + vo/phrases.json (fresh build).
  --from-long = long.mp4 (overlays + mix already in it) + captions_en.srt, for re-cutting an already published episode."""
import json, os, re, subprocess, sys, importlib.util
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "cinema"))
from vertical import window
EP = os.path.abspath(sys.argv[1]); OUT = os.path.abspath(sys.argv[2]); os.makedirs(OUT, exist_ok=True)
FROM_LONG = "--from-long" in sys.argv
YT = "--platform" in sys.argv and sys.argv[sys.argv.index("--platform") + 1] == "youtube"
MIN_D, MAX_D = (20.0, 30.0) if YT else (62.0, 110.0)   # YouTube Shorts 20-30 s (owner 2026-11-14)
KEY = "yshorts" if YT else "shorts"
CTA = "THE FULL FILE IS ON OUR CHANNEL" if YT else "FOLLOW FOR THE NEXT FILE"
spec = importlib.util.spec_from_file_location("episode", os.path.join(EP, "episode.py")); E = importlib.util.module_from_spec(spec); spec.loader.exec_module(E)
T = json.load(open(f"{EP}/timing.json")); ST, VD = T["starts"], T["vdur"]; TOTAL = T["total"]; NL = len(E.LINES)
SHORT = os.environ.get("RIF_SHORT", "RIF")
def disp(t):
    for a, b in E.DISPLAY: t = t.replace(a, b)
    return re.sub(r"\s+", " ", t.replace("…", "...")).strip()
def ts(x): x = max(0, x); return f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}"
def srt_s(s): h, m, r = s.split(":"); sec, ms = r.split(","); return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000
# caption units: (start_s, end_s, text) in episode time
if not FROM_LONG and os.path.exists(f"{EP}/vo/phrases.json"):
    PH = json.load(open(f"{EP}/vo/phrases.json")); CAP = []
    for i in range(NL):
        for ph in PH.get(str(i + 1), []): CAP.append((ST[i] + ph["t0"], ST[i] + ph["t1"], disp(ph["text"])))
else:
    CAP = []
    for blk in open(f"{EP}/captions_en.srt", encoding="utf-8").read().strip().split("\n\n"):
        L = blk.strip().split("\n")
        if len(L) >= 3 and "-->" in L[1]:
            a, b = [srt_s(x.strip()) for x in L[1].split("-->")]; CAP.append((a, b, " ".join(L[2:])))
HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Hook,Big Shoulders Stencil Display Thin Black,128,&H00000000,&H00FFFFFF,&H0000D4FF,&H00000000,0,0,0,0,100,100,2,0,3,22,0,8,70,130,120,1
Style: Cap,Archivo SemiBold ExtraBold,72,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,6,0,5,90,150,0,1
Style: Brand,Big Shoulders Stencil Display Thin Black,44,&H00C44727,&H00FFFFFF,&H00C44727,&H00000000,0,0,0,0,100,100,6,0,1,0,0,8,60,130,190,1
Style: CTA,Courier Prime,40,&H00B0F58C,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,3,0,1,3,0,5,60,130,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
def span(a, b): return ST[a], ST[b] + VD[b] + 0.7   # voice starts on the hook word at 0.0 s (owner 2026-11-14)
ONLY = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None  # 2026-11-20: re-cut selected ids
for sh in E.META.get(KEY, []):
    if ONLY and sh["id"] not in ONLY: continue
    a, b = sh["lines"][0] - 1, sh["lines"][1] - 1
    t0, t1 = span(a, b)
    while t1 - t0 < MIN_D and (b + 1 < NL or a > 0):          # extend to >= 62 s, whole lines only
        nb = b + 1
        if nb < NL and not any(s[0] == "g:end" for s in E.LINES[nb][1]): b = nb  # may run through the bumper; never into the end card
        elif a > 0: a -= 1
        else: break
        t0, t1 = span(a, b)
    D = t1 - t0
    if D < MIN_D: print("WARN", sh["id"], "only", round(D, 1), "s")
    if D > MAX_D: print("WARN", sh["id"], "long", round(D, 1), "s — choose fewer lines")
    sh["lines_used"] = [a + 1, b + 1]
    ev = []
    # hook templates (each Short a different look; frame 0 already shows the huge hook on a bright box, no fade-in)
    TPL = {"yellow": ("&H00000000&", "&H0000D4FF&", "&H001B10E3&"),   # black text on yellow box, [accent] red
           "red":    ("&H00FFFFFF&", "&H001B10E3&", "&H0000D4FF&"),   # white on red, [accent] yellow
           "white":  ("&H00000000&", "&H00FFFFFF&", "&H001B10E3&"),   # black on white, [accent] red
           "blue":   ("&H00FFFFFF&", "&H00C44727&", "&H0000D4FF&")}   # white on stamp blue, [accent] yellow
    keys = list(TPL); tpl = sh.get("tpl") or keys[E.META.get(KEY, []).index(sh) % len(keys)]
    c1, c3, acc = TPL[tpl]
    hook = sh["hook"].replace("<br>", r"\N"); hook = re.sub(r"\[(.+?)\]", r"{\\1c" + acc + r"}\1{\\1c" + c1 + r"}", hook)
    ev.append(f"Dialogue: 2,{ts(0)},{ts(D)},Hook,,0,0,0,,{{\\an8\\pos(540,{sh.get('hy', 78)})\\1c{c1}\\3c{c3}\\fs{sh.get('hs', 112)}}}{hook}")
    ev.append(f"Dialogue: 2,{ts(0)},{ts(D)},Brand,,0,0,0,,{{\\an8\\pos(540,14)\\fs38\\bord3\\3c&HC44727&}} {SHORT} ")
    if sh.get("note"):  # 2026-11-22: optional context/caveat line for the whole clip (legal review), just below the 16:9 picture
        ev.append(f"Dialogue: 2,{ts(0)},{ts(D)},Cap,,0,0,0,,{{\\an5\\pos(540,{sh.get('ny', 1300)})\\fs{sh.get('ns', 30)}\\bord2\\shad0\\1c&HFFFFFF&\\3c&H000000&}}{sh['note']}")
    for (ca, cb, txt) in CAP:
        if cb <= t0 or ca >= t1: continue
        words = txt.split(); groups = [" ".join(words[k:k + 3]) for k in range(0, len(words), 3)]
        tot = sum(len(g) for g in groups) or 1; s = ca - t0; spn = cb - ca
        for g in groups:
            e = s + spn * len(g) / tot
            if 0 <= s < D: ev.append(f"Dialogue: 1,{ts(s)},{ts(min(D, e) - 0.01)},Cap,,0,0,0,,{{\\an5\\pos(530,1400)\\fscx94\\fscy94\\t(0,80,\\fscx100\\fscy100)}}{g.upper()}")
            s = e
    ev.append(f"Dialogue: 3,{ts(D - 3.0)},{ts(D)},CTA,,0,0,0,,{{\\an5\\pos(530,1490)\\fad(200,0)}}{CTA}")
    ass = f"{OUT}/{sh['id']}.ass"; open(ass, "w", encoding="utf-8").write(HEAD + "\n".join(ev) + "\n")
    burn = "" if FROM_LONG else f"ass={EP}/overlay.ass,"
    vf = (f"[0:v]setpts=PTS+{t0:.3f}/TB,{burn}setpts=PTS-STARTPTS[src];" + window("[src]", "[base]", D) +
          f";[base]ass={ass},fade=t=out:st={D - 0.45:.2f}:d=0.45[v]")
    vin = f"{EP}/long.mp4" if FROM_LONG else f"{EP}/video_raw.mp4"
    ain = ["-ss", f"{t0:.3f}", "-t", f"{D:.3f}", "-i", f"{EP}/long.mp4" if FROM_LONG else f"{EP}/mix.wav"]
    out = f"{OUT}/{sh['id']}.mp4"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{t0:.3f}", "-t", f"{D:.3f}", "-i", vin] + ain +
                   ["-filter_complex", vf, "-map", "[v]", "-map", "1:a",
                    "-af", f"afade=t=in:d=0.02,afade=t=out:st={D - 0.5:.2f}:d=0.5,loudnorm=I=-14:TP=-1.5", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                    "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart", out], check=True)
    print(sh["id"], "lines", sh["lines_used"], round(D, 1), "s", out, flush=True)
json.dump({s["id"]: s.get("lines_used") for s in E.META.get(KEY, [])}, open(f"{OUT}/{'y' if YT else ''}lines_used.json", "w"))
