"""Builds the X-ray scanner SVGs used by the profile README. Needs fonttools and pillow.

python build.py                 build assets/ from scripts/screens/
python build.py --import DIR    first refresh scripts/screens/ from capture.cjs PNGs
"""
import base64
import io
import sys
from pathlib import Path
from PIL import Image, ImageOps
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

ROOT = Path(__file__).resolve().parent.parent
OUT, SCREENS = ROOT / "assets", ROOT / "scripts/screens"
DARK, LINE, PALE, MUTED = "#14171a", "#2b3035", "#eef1ef", "#969da3"
LIGHT, ORANGE, GREEN, BLUE, DENSE, RED = "#f1f5f2", "#ee8a1d", "#3f9f4f", "#2566b0", "#16294a", "#d92b2b"
INKS = [BLUE, "#2c7a3b", "#b3560a"]  # darker, so scanned words stay readable
EASE = "calcMode=\"spline\""


class Face:
    def __init__(self, wght, wdth):
        f = TTFont(ROOT / "scripts/fonts/Archivo.ttf")
        self.f = instantiateVariableFont(f, {"wght": wght, "wdth": wdth})
        self.gs, self.cmap = self.f.getGlyphSet(), self.f.getBestCmap()
        self.upm = self.f["head"].unitsPerEm

    def width(self, s, size, track=0):
        return sum(self.gs[self.cmap[ord(c)]].width * size / self.upm + track for c in s) - track

    def path(self, s, size, x=0, y=0, anchor="start", track=0):
        x -= {"start": 0, "middle": .5, "end": 1}[anchor] * self.width(s, size, track)
        k, pen = size / self.upm, SVGPathPen(self.gs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        for c in s:
            g = self.gs[self.cmap[ord(c)]]
            g.draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
            x += g.width * k + track
        return pen.getCommands()


BOLD, TEXT = Face(800, 108), Face(500, 100)


def svg(w, h, body, defs="", radius=20, gap=0):  # gap: clear space below, since READMEs have no margins
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {w} {h+gap}" width="{w}" height="{h+gap}">'
            f'<defs><clipPath id="r"><rect width="{w}" height="{h}" rx="{radius}"/></clipPath>'
            f'<pattern id="sl" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="1" height="4" fill="{BLUE}" opacity=".09"/></pattern>'
            f'<style>.m{{mix-blend-mode:multiply}}.x{{isolation:isolate}}</style>{defs}</defs>'
            f'<g clip-path="url(#r)"><rect width="{w}" height="{h}" fill="{DARK}"/>{body}</g></svg>')


def save(name, s):
    (OUT / name).write_text(s)
    print(f"{name:28}{len(s) // 1024:5} KB")


# ---- real screens ----------------------------------------------------------
INK = {"databreaker": "#a34a00", "listed": "#1f6b30", "veil": "#1d4f94"}
SIZE = {"wide": (1000, 620), "narrow": (600, 677)}
TALL = {"veil": (600, 985)}  # phone screens with their own bottom bar


def import_screens(src):
    SCREENS.mkdir(exist_ok=True)
    for f in sorted(Path(src).glob("*-[ab].png")):
        im = Image.open(f).convert("RGB")
        w = 1500 if "-wide-" in f.name else 780
        im.resize((w, round(im.height * w / im.width)), Image.LANCZOS).save(SCREENS / f"{f.stem}.webp", quality=84, method=6)


def uri(im, q):
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=q, method=6)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()


def screen(stem):
    return "data:image/webp;base64," + base64.b64encode((SCREENS / f"{stem}.webp").read_bytes()).decode()


def xray(stem, w):
    """The same screen seen by the scanner: inverted, in one ink on a light box."""
    im = Image.open(SCREENS / f"{stem}.webp").convert("L")
    im = ImageOps.autocontrast(ImageOps.invert(im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)), cutoff=1)
    return uri(ImageOps.colorize(im, INK[stem.split("-")[0]], LIGHT), 70)


def brackets(x0, y0, x1, y1, q=20):
    return f'<path d="M{x0} {y0+q}V{y0}H{x0+q}M{x1-q} {y0}H{x1}V{y0+q}M{x1} {y1-q}V{y1}H{x1-q}M{x0+q} {y1}H{x0}V{y1-q}" fill="none" stroke="{RED}" stroke-width="3"/>'


def place(stem, x, y, rot, w):
    h, ink = round(w * .62), INK[stem.split("-")[0]]
    return (f'<g class="m" transform="rotate({rot} {x+w/2} {y+h/2})"><image href="{xray(stem, 760)}" x="{x}" y="{y}" width="{w}" height="{h}"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{ink}" fill-opacity=".1" stroke="{ink}" stroke-width="3"/></g>')


# ---- hero ------------------------------------------------------------------
def hero(name, w, h, fit, base, items, win, still=False):
    size = 100 * fit / BOLD.width("Guilherme", 100, -1)
    x = (w - fit) / 2
    defs = f'<path id="n" d="{BOLD.path("Guilherme", size, x, base[0], track=-size/100)}{BOLD.path("Sabatini", size, x, base[1], track=-size/100)}"/>'
    a, b = -win, w
    vals, times = f"{a};{b};{b};{a};{a}", "0;.46;.5;.96;1"
    sp = ".45 .05 .55 .95;0 0 1 1;.45 .05 .55 .95;0 0 1 1"
    rest = w * .3
    move = lambda off: "" if still else f'<animate attributeName="x" dur="15s" begin="-3.2s" repeatCount="indefinite" values="{";".join(str(float(v)+off) for v in vals.split(";"))}" keyTimes="{times}" {EASE} keySplines="{sp}"/>'
    defs += (f'<clipPath id="w"><rect x="{rest}" y="0" width="{win}" height="{h}">{move(0)}</rect></clipPath>')
    body = (f'<use href="#n" fill="{PALE}"/>'
            f'<g clip-path="url(#w)"><g class="x"><rect width="{w}" height="{h}" fill="{LIGHT}"/>'
            + "".join(place(*i) for i in items) +
            f'<use href="#n" class="m" fill="{DENSE}" fill-opacity=".8" stroke="{DENSE}" stroke-width="{size/60:.1f}"/>'
            f'<rect width="{w}" height="{h}" fill="url(#sl)"/></g></g>'
            f'<rect x="{rest}" width="4" height="{h}" fill="{RED}">{move(0)}</rect><rect x="{rest+win-4}" width="4" height="{h}" fill="{RED}">{move(win-4)}</rect>')
    save(name, svg(w, h, body, defs))


WIDE = [("databreaker-wide-en-a", -20, 16, -5, 470), ("listed-wide-en-a", 365, 214, 4, 470), ("veil-wide-en-b", 748, 24, -4, 470)]
NARROW = [("databreaker-wide-en-a", -20, 24, -6, 330), ("listed-wide-en-a", 120, 296, 5, 340), ("veil-wide-en-b", 296, 40, -4, 330)]

# ---- conveyor --------------------------------------------------------------
ROWS = [["Python", "TypeScript", "JavaScript", "SQL", "C", "C++", "C#", "Java", "Go", "Rust", "Swift", "R"],
        ["React", "Next.js", "Tailwind CSS", "Supabase", "PostgreSQL", "Node.js", "Playwright", "Git"]]


def belt(name, w, win, still=False):
    h, size, defs, dark, light = 280, 52, "", "", ""
    for r, words in enumerate(ROWS):
        y, x, trays, inner = 30 + r * 116, 0, "", ""
        d = ""
        for i, word in enumerate(words):
            tw = BOLD.width(word, size) + 64
            c = INKS[i % 3]
            trays += f'<rect x="{x:.0f}" y="{y}" width="{tw:.0f}" height="104" rx="16"/>'
            p = BOLD.path(word, size, x + 32, y + 70)
            d += p
            inner += f'<path d="{p}" class="m" fill="{c}" fill-opacity=".92"/>'
            x += tw + 14
        defs += f'<g id="t{r}">{trays}</g><path id="d{r}" d="{d}"/><g id="i{r}">{inner}</g>'
        n = int(w // x) + 2
        rng = [f"0 0", f"{-x:.0f} 0"][:: 1 if r == 0 else -1]
        anim = "" if still else f'<animateTransform attributeName="transform" type="translate" dur="{x/44:.0f}s" repeatCount="indefinite" values="{rng[0]};{rng[1]}"/>'
        rep = lambda ref, extra="": "".join(f'<use href="#{ref}{r}" x="{k*x:.0f}" {extra}/>' for k in range(n))
        dark += f'<g>{anim}{rep("t", f"""fill="#1d2125" stroke="{LINE}" stroke-width="2" """)}{rep("d", f"""fill="{PALE}" """)}</g>'
        light += f'<g>{anim}{rep("t", f"""class="m" fill="{ORANGE}" fill-opacity=".14" stroke="{ORANGE}" stroke-width="4" """)}{rep("i")}</g>'
    x0 = (w - win) / 2
    defs += f'<clipPath id="w"><rect x="{x0}" width="{win}" height="{h}"/></clipPath>'
    body = (dark + f'<g clip-path="url(#w)"><g class="x"><rect width="{w}" height="{h}" fill="{LIGHT}"/>{light}<rect width="{w}" height="{h}" fill="url(#sl)"/></g></g>'
            f'<path d="M{x0+2} 0V{h}M{x0+win-2} 0V{h}" stroke="{RED}" stroke-width="4"/>')
    save(name, svg(w, h, body, defs))


# ---- project cards ---------------------------------------------------------
def project(name, size, loc, out, still=False, begin=0):
    """One real screen; the scanner crosses it and leaves the next real screen behind, then goes back."""
    w, h = TALL.get(name, SIZE[size]) if size == "narrow" else SIZE[size]
    stem, band = f"{name}-{size}-{loc}", round(w * .2)
    times, sp = "0;.3;.46;.8;.96;1", "0 0 1 1;.45 .05 .55 .95;0 0 1 1;.45 .05 .55 .95;0 0 1 1"
    def move(attr, a, b):
        if still:
            return ""
        return f'<animate attributeName="{attr}" dur="11s" begin="{begin}s" repeatCount="indefinite" values="{a};{a};{b};{b};{a};{a}" keyTimes="{times}" {EASE} keySplines="{sp}"/>'
    a, b, rest, box = -band - 6, w + 6, round(w * .4), f'width="{w}" height="{h}"'
    defs = (f'<clipPath id="b"><rect x="{-band}" width="{rest+band+band/2 if still else 0}" height="{h}">{move("width", 0, w+2*band)}</rect></clipPath>'
            f'<clipPath id="w"><rect x="{rest if still else a}" width="{band}" height="{h}">{move("x", a, b)}</rect></clipPath>')
    if not still:  # screen B ends under the middle of the band
        defs = defs.replace(f'values="0;0;{w+2*band};{w+2*band};0;0"', f'values="{a+1.5*band};{a+1.5*band};{b+1.5*band};{b+1.5*band};{a+1.5*band};{a+1.5*band}"')
    edge = lambda off: f'<rect x="{(rest if still else a)+off}" width="4" height="{h}" fill="{RED}">{move("x", a+off, b+off)}</rect>'
    body = (f'<image href="{screen(stem+"-a")}" {box}/><g clip-path="url(#b)"><image href="{screen(stem+"-b")}" {box}/></g>'
            f'<g clip-path="url(#w)"><image href="{xray(stem+"-b", 1000 if size == "wide" else 600)}" {box}/><rect {box} fill="url(#sl)"/></g>{edge(0)}{edge(band-4)}'
            f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="15" fill="none" stroke="{LINE}" stroke-width="2"/>')
    save(out, svg(w, h, body, defs, radius=16))


# ---- luggage tags ----------------------------------------------------------
def tag(name, label):
    tw = TEXT.width(label, 34)
    w = round(tw + 190)
    bars = "".join(f'<rect x="{w-84+x}" y="24" width="{b}" height="48"/>' for x, b in [(0, 4), (8, 2), (14, 6), (24, 2), (30, 4), (38, 8), (50, 2), (56, 4)])
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 96" width="{w}" height="96"><path fill-rule="evenodd" d="M30 2H{w-14}a12 12 0 0 1 12 12V82a12 12 0 0 1-12 12H30L2 66V30ZM36 38a10 10 0 1 0 0 20 10 10 0 0 0 0-20Z" fill="{LIGHT}" stroke="{DENSE}" stroke-width="2"/>'
         f'<path d="{TEXT.path(label, 34, 68, 60)}" fill="{DARK}"/><g fill="{DARK}">{bars}</g></svg>')
    save(name, s)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    if sys.argv[1:2] == ["--import"]:
        import_screens(sys.argv[2])
    for st in (False, True):
        sfx = "-still" if st else ""
        hero(f"hero{sfx}.svg", 1200, 520, 1090, (238, 440), WIDE, 340, st)
        hero(f"hero-narrow{sfx}.svg", 600, 520, 540, (235, 345), NARROW, 220, st)
        belt(f"belt{sfx}.svg", 1200, 380, st)
        belt(f"belt-narrow{sfx}.svg", 600, 260, st)
        for i, n in enumerate(("databreaker", "listed", "veil")):
            for size in ("wide", "narrow"):
                mid = "-narrow" if size == "narrow" else ""
                project(n, size, "en", f"{n}{mid}{sfx}.svg", st, begin=-3.6 * i)
    for n, l in [("linkedin", "LinkedIn"), ("x", "X"), ("pt", "Português"), ("en", "English")]:
        tag(f"tag-{n}.svg", l)
