"""Write the round-1 icon candidates (monochrome SVG) into design/icons/."""
import pathlib, re, sys

root = pathlib.Path(sys.argv[1])
HEAD = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 144 144" width="144" height="144">\n'

def write(rel, body):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(HEAD + body.strip() + "\n</svg>\n")

# ---- outline: 6 px strokes, miter corners, square ends
O = '<g fill="none" stroke="currentColor" stroke-width="6" stroke-linejoin="miter" stroke-linecap="square">\n'
write("plugin/outline-chart-bubble.svg", O + '''  <path d="M18 24 H126 V100 H64 L40 122 V100 H18 Z"/>
</g>
<g class="accent" fill="none" stroke="currentColor" stroke-width="6" stroke-linecap="square">
  <path d="M48 82 V68"/><path d="M72 82 V46"/><path d="M96 82 V58"/>
</g>''')
write("live/outline-people-live.svg", O + '''  <circle cx="56" cy="50" r="16"/>
  <path d="M26 120 V108 C26 92 40 82 56 82 C72 82 86 92 86 108 V120"/>
  <circle cx="100" cy="58" r="12"/>
  <path d="M104 86 C116 89 122 98 122 110 V120"/>
</g>
<circle class="accent" cx="114" cy="24" r="9" fill="currentColor"/>''')
write("totals/outline-sigma.svg", O + '''  <path d="M36 30 V24 H108 V36"/>
  <path d="M36 114 V120 H108 V108"/>
</g>
<path class="accent" d="M36 24 L76 72 L36 120" fill="none" stroke="currentColor" stroke-width="6" stroke-linejoin="miter"/>''')
write("trend/outline-bars-today.svg", O + '''  <path d="M16 124 H128"/>
  <rect x="22" y="76" width="14" height="38"/>
  <rect x="44" y="54" width="14" height="60"/>
  <rect x="66" y="68" width="14" height="46"/>
  <rect x="88" y="42" width="14" height="72"/>
</g>
<rect class="accent" x="107" y="17" width="20" height="100" fill="currentColor"/>''')

# ---- rounded: 10 px strokes, round corners and ends
R = '<g fill="none" stroke="currentColor" stroke-width="10" stroke-linejoin="round" stroke-linecap="round">\n'
write("plugin/rounded-chart-bubble.svg", R + '''  <path d="M22 28 H122 V96 H66 L44 118 V96 H22 Z"/>
</g>
<g class="accent" fill="none" stroke="currentColor" stroke-width="10" stroke-linecap="round">
  <path d="M50 78 V68"/><path d="M72 78 V50"/><path d="M94 78 V60"/>
</g>''')
write("live/rounded-people-live.svg", R + '''  <circle cx="56" cy="50" r="16"/>
  <path d="M26 118 V110 C26 94 40 84 56 84 C72 84 86 94 86 110 V118"/>
  <circle cx="100" cy="60" r="11"/>
  <path d="M106 88 C116 91 122 100 122 110 V118"/>
</g>
<circle class="accent" cx="116" cy="24" r="10" fill="currentColor"/>''')
write("totals/rounded-sigma.svg", R + '''  <path d="M38 28 H106 V34"/>
  <path d="M38 116 H106 V110"/>
</g>
<path class="accent" d="M38 28 L74 72 L38 116" fill="none" stroke="currentColor" stroke-width="10" stroke-linejoin="round" stroke-linecap="round"/>''')
write("trend/rounded-bars-today.svg", '''<g fill="none" stroke="currentColor" stroke-width="14" stroke-linecap="round">
  <path d="M26 116 V86"/><path d="M49 116 V64"/><path d="M72 116 V80"/><path d="M95 116 V50"/>
</g>
<path class="accent" d="M118 116 V28" fill="none" stroke="currentColor" stroke-width="14" stroke-linecap="round"/>''')

# ---- filled: solid shapes with knocked-out details
write("plugin/filled-chart-bubble.svg", '''<path fill="currentColor" fill-rule="evenodd" d="M16 22 H128 V102 H66 L40 126 V102 H16 Z M38 56 V90 H58 V56 Z M62 38 V90 H82 V38 Z M86 50 V90 H106 V50 Z"/>
<g class="accent" fill="currentColor"><rect x="42" y="60" width="12" height="26"/><rect x="66" y="42" width="12" height="44"/><rect x="90" y="54" width="12" height="32"/></g>''')
write("live/filled-people-live.svg", '''<g fill="currentColor">
  <circle cx="56" cy="48" r="18"/>
  <path d="M22 124 V110 C22 92 38 80 56 80 C74 80 90 92 90 110 V124 Z"/>
  <circle cx="102" cy="58" r="13"/>
  <path d="M96 124 V110 C96 100 94 92 90 86 C94 85 98 84 102 84 C116 84 126 94 126 108 V124 Z"/>
</g>
<circle class="accent" cx="116" cy="24" r="11" fill="currentColor"/>''')
write("totals/filled-sigma.svg", '''<g fill="currentColor">
  <path d="M32 20 H112 V46 H96 V36 H32 Z"/>
  <path d="M32 108 H96 V98 H112 V124 H32 Z"/>
</g>
<path class="accent" fill="currentColor" d="M32 36 H56 L86 72 L56 108 H32 L62 72 Z"/>''')
write("trend/filled-bars-today.svg", '''<g fill="currentColor">
  <rect x="16" y="122" width="112" height="8"/>
  <rect x="18" y="84" width="16" height="32"/>
  <rect x="41" y="62" width="16" height="54"/>
  <rect x="64" y="76" width="16" height="40"/>
  <rect x="87" y="46" width="16" height="70"/>
</g>
<rect class="accent" x="110" y="18" width="16" height="98" fill="currentColor"/>''')

# ---- pixel: 12 px cells, centred
def pixel(rel, rows):
    cells = [(c, r, ch) for r, row in enumerate(rows) for c, ch in enumerate(row) if ch in "#a"]
    cs = [c for c, _, _ in cells]; rs = [r for _, r, _ in cells]
    w = (max(cs) - min(cs) + 1) * 12; h = (max(rs) - min(rs) + 1) * 12
    ox = (144 - w) / 2 - min(cs) * 12; oy = (144 - h) / 2 - min(rs) * 12
    def rects(kind):
        return "".join(f'<rect x="{ox + c * 12:g}" y="{oy + r * 12:g}" width="12" height="12"/>' for c, r, ch in cells if ch == kind)
    body = f'<g fill="currentColor">{rects("#")}</g>'
    if any(ch == "a" for *_, ch in cells):
        body += f'\n<g class="accent" fill="currentColor">{rects("a")}</g>'
    write(rel, body)

pixel("plugin/pixel-chart-bubble.svg", [
    "##########", "#........#", "#...a....#", "#...a.a..#", "#.a.a.a..#", "#.a.a.a..#", "#........#",
    "##########", ".##.......", ".#........"])
pixel("live/pixel-people-live.svg", [
    "........aa", ".###....aa", ".###......", ".###...##.", ".......##.", ".###......", "#####..##.",
    "#####.####", "#####.####", "#####.####"])
pixel("totals/pixel-sigma.svg", [
    ".#########", ".aa.....##", "..aa......", "...aa.....", "....aa....", "....aa....", "...aa.....",
    "..aa......", ".aa.....##", ".#########"])
pixel("trend/pixel-bars-today.svg", [
    "........a", "........a", "......#.a", "......#.a", "..#...#.a", "..#.#.#.a", "#.#.#.#.a", "#.#.#.#.a",
    ".........", "#########"])

# ---- the d-party mark (from the d-party repository, MIT): plugin and category candidates
src = pathlib.Path(sys.argv[2]).read_text()
d = re.search(r'LOGO_PATH =\s*"([^"]+)"', src).group(1)
write("plugin/mark-dp.svg", f'<path fill="currentColor" fill-rule="evenodd" transform="translate(12 12) scale(0.12)" d="{d}"/>')
print("ok")
