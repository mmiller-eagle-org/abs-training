"""Desktop header search animation test (run by .github/workflows/pages-build-check.yml on every pull request).

Slows the page's animations 10x, then freezes and screenshots the header bar frame by frame while the search opens and
closes, at 1024, 1280, 1440, 1920 and 2560px. In every frame: no white pixels between the logo and the field's own outline
(its painted left edge, including the stretch transform and clip-path, less the 4px focus ring), so there is never a second
white bar; nothing white past the red Search button; only one red shape; nothing touching the logo. It also checks that
the field settles softly (overshoot visible but at most 1% of its width) exactly on its final edge, and that suggestions stay hidden until the
field has finished growing.

  python tests/search_animation.py _site [--channel msedge] [--shots folder]   (saves a few frames and a GIF at 1440)
Needs: pip install playwright pillow && python -m playwright install chromium
"""
import sys, os, io, mimetypes
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
from PIL import Image
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36 Edg/130.0.0.0"
B = "https://abs-training.com"
def opt(name):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None
SITE = sys.argv[1]
SHOTS = opt('--shots')
CHANNEL = opt('--channel')
if SHOTS: os.makedirs(SHOTS, exist_ok=True)
results = []

def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (" - " + str(detail)[:300] if detail != "" else ""))

def serve(route):
    path = urlparse(route.request.url).path
    f = os.path.join(SITE, path.lstrip("/").replace("/", os.sep))
    if os.path.isdir(f): f = os.path.join(f, "index.html")
    if not os.path.isfile(f): return route.fulfill(status=404, body="not found")
    route.fulfill(status=200, body=open(f, "rb").read(), content_type=mimetypes.guess_type(f)[0] or "text/html")

def runs(img, y, x0, x1):
    px = img.load(); out = []; start = None
    for x in range(x0, x1):
        r, g, b = px[x, y][:3]
        white = r > 225 and g > 225 and b > 225
        if white and start is None: start = x
        if not white and start is not None:
            if x - start >= 3: out.append((start, x - 1))
            start = None
    if start is not None and x1 - start >= 3: out.append((start, x1 - 1))
    return out

def runs_red(img, y, x0, x1):
    px = img.load(); out = []; start = None
    for x in range(x0, x1):
        r, g, b = px[x, y][:3]
        red = r > 170 and g < 90 and b < 100
        if red and start is None: start = x
        if not red and start is not None:
            if x - start >= 3: out.append((start, x - 1))
            start = None
    if start is not None: out.append((start, x1 - 1))
    return out

GEOM = """() => { const b = document.getElementById('header-search-panel').getBoundingClientRect();
  const l = document.querySelector('nav a[aria-label*="home"] img').getBoundingClientRect(); const t = document.querySelector('[data-search-toggle]').getBoundingClientRect();
  return { top: b.top, left: b.left, right: b.right, logo: l.right - l.width * 45 / 1950, toggle: t.right }; }"""
POPUP = "(() => { const p = document.querySelector('#header-search-panel [data-search-popup]'); return !p.hidden && getComputedStyle(p).visibility === 'visible'; })()"
BUSY = "document.querySelector('[data-search-field]').getAnimations().length > 0"

with sync_playwright() as p:
    br = p.chromium.launch(**({"channel": CHANNEL} if CHANNEL else {}))
    for w in (1024, 1280, 1440, 1920, 2560):
        ctx = br.new_context(viewport={"width": w, "height": 600}, user_agent=UA, device_scale_factor=1)
        ctx.add_init_script("localStorage.setItem('abs_consent_v1', JSON.stringify({analytics:false, ads:false, ts:Date.now()}));")
        ctx.route(B + "/**", serve); ctx.route("**/googletagmanager.com/**", lambda r: r.abort()); ctx.set_default_navigation_timeout(90000)
        pg = ctx.new_page(); pg.goto(B + "/")
        # Tailwind (CDN) must have styled the nav (z-50, above the scrim) before the search is used
        pg.wait_for_function("window.tailwind && getComputedStyle(document.querySelector('nav[aria-label=\"Primary navigation\"]')).zIndex === '50'", timeout=60000)
        pg.wait_for_timeout(1500)
        cdp = ctx.new_cdp_session(pg); cdp.send("Animation.enable")
        # final geometry
        pg.click('[data-search-toggle]'); pg.wait_for_timeout(1200); g = pg.evaluate(GEOM); pg.click('[data-search-close]' if pg.locator('[data-search-close]').count() else '[data-search-toggle]'); pg.wait_for_timeout(800)
        y_fill, y_ring, y_mid = int(g['top']) + 2, int(g['top']) - 3, int(g['top']) + 8
        # the header may sit below the universal bar: capture down to the bottom of the main nav
        bar_bottom = int(pg.evaluate("document.querySelector('nav[aria-label=\"Primary navigation\"]').getBoundingClientRect().bottom"))
        x0, x1 = int(g['logo']) + 1, int(g['toggle']) - 2
        cdp.send("Animation.setPlaybackRate", {"playbackRate": 0.1})
        frames, lefts, bad, popup_early = [], [], [], []
        # The field's outline in this frame: its painted left edge (box with the stretch transform, inside the clip-path),
        # or the focus-ring element where there is one, less the 4px focus ring
        OUTLINE = """() => { const f = document.querySelector('[data-search-field]'); const fb = f.getBoundingClientRect(); const scale = fb.width / f.offsetWidth;
          const m = getComputedStyle(f).clipPath.match(/^inset\\((.*?) round/); const parts = m ? m[1].split(/ (?![^(]*\\))/) : ['0px'];
          const v = parts[3] || parts[1] || parts[0]; let px = 0; const pc = v.match(/(-?[\\d.]+)%/); if (pc) px += parseFloat(pc[1]) / 100 * f.offsetWidth;
          const ps = v.replace(/-?[\\d.]+%/, '').match(/(-|\\+)?\\s*(-?[\\d.]+)px/); if (ps) px += (ps[1] === '-' ? -1 : 1) * parseFloat(ps[2]);
          const ring = document.querySelector('.hs-ring'); const painted = Math.max(fb.left, fb.left + px * scale);
          return [ring ? Math.max(ring.getBoundingClientRect().left, painted) - 4 : painted - 4, painted, getComputedStyle(f).opacity]; }"""
        def grab(phase):
            # freeze the timeline so the measurements and the screenshot show the same frame
            cdp.send("Animation.setPlaybackRate", {"playbackRate": 0})
            busy = pg.evaluate(BUSY); vis = pg.evaluate(POPUP); outline, painted, opacity = pg.evaluate(OUTLINE)
            img = Image.open(io.BytesIO(pg.screenshot(clip={"x": 0, "y": 0, "width": w, "height": bar_bottom}, animations="allow"))).convert("RGB")
            cdp.send("Animation.setPlaybackRate", {"playbackRate": 0.1})
            pg.wait_for_timeout(60)
            frames.append(img)
            if float(opacity) < 0.05: return busy
            # no white anywhere between the logo and the field's own outline (2px allowance for anti-aliasing)
            for y in (y_fill, y_mid, y_ring):
                stray = runs(img, y, x0, max(x0, int(outline) - 2))
                if stray: bad.append((phase, len(frames), 'white outside the outline', y, stray[:2], round(outline, 1)))
            fill = runs(img, y_fill, x0, x1)
            if fill:
                lefts.append(painted)
                if fill[0][0] <= g['logo'] + 3: bad.append((phase, len(frames), 'touches the logo', fill[0][0]))
                # one shape: after the field starts, no white beyond its right end (the red button covers it)
                tail = [r for r in fill if r[0] > g['right'] + 1]
                if tail: bad.append((phase, len(frames), 'white past the red button', tail))
            reds = runs_red(img, y_mid, x0, x1 + 2)
            if len(reds) > 1: bad.append((phase, len(frames), 'two red shapes', reds))
            if phase == 'open' and busy and vis and painted > g['left'] + 4: popup_early.append(len(frames))
            return busy
        pg.click('[data-search-toggle]')
        for i in range(60):
            if not grab('open') and i > 3: break
        n_open = len(frames); n_open_lefts = len(lefts)
        cdp.send("Animation.setPlaybackRate", {"playbackRate": 1}); pg.wait_for_timeout(900)
        settled_now = pg.evaluate(OUTLINE)[1]
        cdp.send("Animation.setPlaybackRate", {"playbackRate": 0.1})
        pg.keyboard.press('Escape')
        for i in range(40):
            if not grab('close') and i > 3: break
        check("%d every frame is one white shape (and one red button) inside its own outline, clear of the logo" % w, not bad, bad[:4])
        settled = settled_now
        width = g['right'] - g['left']
        over = (g['left'] - min(lefts[:n_open_lefts])) if lefts else 0
        check("%d subtle settle: overshoot visible but at most 1%% of the field, then settles exactly" % w,
              lefts and 0.5 <= over <= 0.01 * width + 0.5 and abs(settled - g['left']) <= 1.5, (round(over, 1), round(0.01 * width, 1), settled, g['left']))
        check("%d suggestions wait until the field has grown" % w, not popup_early, popup_early[:5])
        print("   frames: open %d, close %d" % (n_open, len(frames) - n_open))
        if w == 1440 and SHOTS:
            for k in (3, 7, 11):
                if k < n_open: frames[k].save(os.path.join(SHOTS, "mid-%02d-1440.png" % k))
            small = [f.resize((960, int(960 * f.height / f.width))) for f in frames]
            small[0].save(os.path.join(SHOTS, "open-close-1440.gif"), save_all=True, append_images=small[1:], duration=70, loop=0)
        ctx.close()
    br.close()
passed = sum(ok for _, ok, _ in results)
print("Search animation: %d / %d checks passed" % (passed, len(results)))
sys.exit(0 if passed == len(results) else 1)
