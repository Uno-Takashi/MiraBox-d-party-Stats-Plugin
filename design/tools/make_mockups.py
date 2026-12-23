"""Write control-bar (176x112) and key-face (144x144) mockups for round 1 into design/knob and design/key."""
import pathlib, sys

root = pathlib.Path(sys.argv[1])
FONT = 'font-family="Segoe UI, Helvetica, Arial, DejaVu Sans, sans-serif"'
THEMES = {
    "mono": dict(bg="#000000", fg="#ffffff", cap="#ffffff", dim="#3c3c3c", bar="#8a8a8a", accent="#ffffff",
                 faded="#5a5a5a", warn="#ffffff", off="#6e6e6e"),
    "red": dict(bg="#000000", fg="#ffffff", cap="#ffffff", dim="#3a1416", bar="#8a8a8a", accent="#fb2c36",
                faded="#5a5a5a", warn="#f5a623", off="#6e6e6e"),
    "blue": dict(bg="#000000", fg="#ffffff", cap="#ffffff", dim="#16263a", bar="#8a8a8a", accent="#60a5fa",
                 faded="#5a5a5a", warn="#f5a623", off="#6e6e6e"),
}

def t(x, y, s, size, fill, anchor="start", weight="normal"):
    s = s.replace("&", "&amp;").replace("<", "&lt;")
    return f'<text x="{x}" y="{y}" {FONT} font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{s}</text>'

def svg(w, h, bg, parts):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">\n'
            f'<rect width="{w}" height="{h}" fill="{bg}"/>\n' + "\n".join(parts) + "\n</svg>\n")

def note(state, c):
    """Top-right note per shared state: (text, colour)."""
    return {"stale": ("3m ago", c["warn"]), "offline": ("OFFLINE", c["off"])}.get(state, ("", c["fg"]))

def vcol(state, c):
    return c["faded"] if state in ("stale", "offline") else c["fg"]

def put(folder, name, text):
    p = root / folder / f"{name}.svg"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)

STATES = ["normal", "loading", "stale", "offline"]

# ---------- live knob
LIVE = {"normal": ("10", "6"), "loading": ("--", "--"), "stale": ("10", "6"), "offline": ("--", "--")}
def live_a(c, st):
    u, r = LIVE[st]; v = vcol(st, c); n, nc = note(st, c)
    return svg(176, 112, c["bg"], [
        f'<circle cx="22" cy="22" r="5" fill="{c["accent"] if st == "normal" else c["faded"]}"/>',
        t(33, 27, "LIVE", 14, c["cap"]), t(160, 27, n, 12, nc, "end"),
        t(48, 76, u, 34, v, "middle"), t(128, 76, r, 34, v, "middle"),
        t(48, 98, "users", 13, c["cap"], "middle"), t(128, 98, "rooms", 13, c["cap"], "middle"),
        f'<rect x="87" y="48" width="2" height="52" fill="{c["dim"]}"/>'])
def live_b(c, st):
    u, r = LIVE[st]; v = vcol(st, c); n, nc = note(st, c)
    return svg(176, 112, c["bg"], [
        f'<circle cx="22" cy="22" r="5" fill="{c["accent"] if st == "normal" else c["faded"]}"/>',
        t(33, 27, "LIVE", 14, c["cap"]), t(160, 27, n, 12, nc, "end"),
        t(18, 62, "USERS", 13, c["cap"]), t(160, 66, u, 28, v, "end"),
        t(18, 96, "ROOMS", 13, c["cap"]), t(160, 100, r, 28, v, "end")])

# ---------- totals knob
TOT = {"normal": ("365 DAYS", 3, ("52,827", "9,214", "486,301")), "loading": ("30 DAYS", 2, ("--", "--", "--")),
       "stale": ("365 DAYS", 3, ("52,827", "9,214", "486,301")), "offline": ("7 DAYS", 1, ("--", "--", "--"))}
COMPACT = {"52,827": "52.8k", "9,214": "9,214", "486,301": "486k", "--": "--"}
def dots(c, idx, x0, y, n=4):
    return "".join(f'<circle cx="{x0 + i * 12}" cy="{y}" r="3.5" fill="{c["accent"] if i == idx else c["dim"]}"/>' for i in range(n))
def tot_a(c, st):
    per, idx, vals = TOT[st]; v = vcol(st, c); n, nc = note(st, c)
    parts = [t(18, 27, per, 15, c["cap"], weight="bold")]
    parts.append(t(160, 27, n, 12, nc, "end") if n else dots(c, idx, 124, 22))
    for i, (cap, val) in enumerate(zip(("USERS", "ROOMS", "REACTIONS"), vals)):
        y = 56 + i * 23
        parts += [t(18, y, cap, 12, c["cap"]), t(160, y + 1, "486.3k" if val == "486,301" else val, 20, v, "end")]
    return svg(176, 112, c["bg"], parts)
def tot_b(c, st):
    per, idx, vals = TOT[st]; v = vcol(st, c); n, nc = note(st, c)
    parts = [t(18, 27, per, 15, c["cap"], weight="bold")]
    parts.append(t(160, 27, n, 12, nc, "end") if n else dots(c, idx, 124, 22))
    for i, (cap, val) in enumerate(zip(("users", "rooms", "reacts"), vals)):
        x = 33 + i * 55
        parts += [t(x, 74, COMPACT[val], 21, v, "middle"), t(x, 96, cap, 12, c["cap"], "middle")]
    return svg(176, 112, c["bg"], parts)

# ---------- trend knob
SER7 = [96, 140, 120, 88, 152, 171, 64]
SER30 = [70, 82, 95, 60, 110, 130, 90, 75, 88, 102, 140, 120, 66, 80, 99, 105, 118, 92, 70, 84, 96, 140, 120, 88,
         152, 171, 133, 110, 96, 64]
TR = {"normal": ("ENTRIES", "7 DAYS", SER7, "64"), "loading": ("ENTRIES", "7 DAYS", None, "--"),
      "stale": ("ENTRIES", "7 DAYS", SER7, "64"), "offline": ("ROOMS", "7 DAYS", None, "--"),
      "window-30": ("ENTRIES", "30 DAYS", SER30, "64")}
def bars(c, series, x0, x1, ybase, hmax, st, n=7):
    if series is None:
        k = n; w = (x1 - x0) / k
        return "".join(f'<rect x="{x0 + i * w + w * 0.15:.1f}" y="{ybase - 2}" width="{w * 0.7:.1f}" height="2" fill="{c["dim"]}"/>' for i in range(k))
    k = len(series); w = (x1 - x0) / k; m = max(series)
    out = []
    for i, val in enumerate(series):
        h = max(2, hmax * val / m); last = i == k - 1
        col = c["faded"] if st == "stale" else (c["accent"] if last else c["bar"])
        out.append(f'<rect x="{x0 + i * w + w * 0.15:.1f}" y="{ybase - h:.1f}" width="{max(1.5, w * 0.7):.1f}" height="{h:.1f}" fill="{col}"/>')
    return "".join(out)
def tr_a(c, st):
    ser, win, data, today = TR[st]; v = vcol(st, c); n, nc = note(st, c)
    parts = [t(18, 27, ser, 14, c["cap"], weight="bold"), t(18, 44, win, 12, c["cap"])]
    parts += [t(160, 27, n, 12, nc, "end")] if n else [t(160, 40, today, 26, v, "end"), t(160 - 8 - 13 * len(today), 40, "today", 12, c["cap"], "end")]
    parts.append(bars(c, data, 18, 158, 100, 46, st, 30 if win.startswith("30") else 7))
    return svg(176, 112, c["bg"], parts)
def tr_b(c, st):
    ser, win, data, today = TR[st]; v = vcol(st, c); n, nc = note(st, c)
    parts = [t(18, 27, ser, 14, c["cap"], weight="bold"), t(160, 27, n or win, 12, nc if n else c["cap"], "end"),
             t(18, 80, today, 34, v), t(18, 100, "today", 12, c["cap"])]
    parts.append(bars(c, data, 82, 160, 100, 58, st, 30 if win.startswith("30") else 7))
    return svg(176, 112, c["bg"], parts)

# ---------- key faces
def key_live(c, st, mode):
    u, r = LIVE[st]; v = vcol(st, c); n, nc = note(st, c)
    parts = [f'<circle cx="20" cy="20" r="5" fill="{c["accent"] if st == "normal" else c["faded"]}"/>', t(31, 25, "LIVE", 14, c["cap"])]
    if n: parts.append(t(132, 25, n, 12, nc, "end"))
    if mode == "both":
        parts += [t(18, 72, u, 34, v), t(132, 72, "users", 13, c["cap"], "end"),
                  t(18, 120, r, 34, v), t(132, 120, "rooms", 13, c["cap"], "end")]
    else:
        parts += [t(72, 92, u, 48, v, "middle"), t(72, 122, "users", 14, c["cap"], "middle")]
    return svg(144, 144, c["bg"], parts)
def key_tot(c, st):
    per, idx, vals = TOT[st]; v = vcol(st, c); n, nc = note(st, c)
    parts = [t(18, 27, per, 14, c["cap"], weight="bold")]
    if n: parts.append(t(132, 46, n, 12, nc, "end"))
    parts += [t(72, 92, vals[0], 34, v, "middle"), t(72, 122, "users", 14, c["cap"], "middle")]
    return svg(144, 144, c["bg"], parts)
def key_tr(c, st):
    ser, win, data, today = TR[st]; v = vcol(st, c); n, nc = note(st, c)
    parts = [t(18, 27, ser, 14, c["cap"], weight="bold"), t(126, 27, n or win.replace(" DAYS", "D"), 12, nc if n else c["cap"], "end"),
             t(18, 74, today, 34, v), t(126, 74, "today", 12, c["cap"], "end")]
    parts.append(bars(c, data, 18, 128, 124, 38, st, 30 if win.startswith("30") else 7))
    return svg(144, 144, c["bg"], parts)

for th, c in THEMES.items():
    for i, st in enumerate(STATES):
        put("knob/live", f"a{i}-{st}-{th}", live_a(c, st)); put("knob/live", f"b{i}-{st}-{th}", live_b(c, st))
        put("knob/totals", f"a{i}-{st}-{th}", tot_a(c, st)); put("knob/totals", f"b{i}-{st}-{th}", tot_b(c, st))
    for i, st in enumerate(STATES + ["window-30"]):
        put("knob/trend", f"a{i}-{st}-{th}", tr_a(c, st)); put("knob/trend", f"b{i}-{st}-{th}", tr_b(c, st))
    for i, (st, mode) in enumerate([("normal", "both"), ("normal", "users"), ("stale", "both"), ("offline", "both")]):
        put("key/live", f"k{i}-{st}-{mode}-{th}", key_live(c, st, mode))
    for i, st in enumerate(STATES):
        put("key/totals", f"k{i}-{st}-{th}", key_tot(c, st))
    for i, st in enumerate(STATES + ["window-30"]):
        put("key/trend", f"k{i}-{st}-{th}", key_tr(c, st))
print("ok")
