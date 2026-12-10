"""Desktop edge alignment test (run by .github/workflows/pages-build-check.yml on every pull request).

Two reference edges on every desktop page: the left edge of the logo's VISIBLE artwork and the right edge of the
Log In button's outline. Both must equal the page container's content edges, and the key blocks of each page must start
(and, for full-width blocks, end) on them, within 1px, at 1024, 1280, 1440, 1920 and 2560px with real scrollbars.
Artwork with built-in empty margins is measured by its visible edge (logo PNG padding 45/1950 each side, Setting The
Standard white space 6.2% on the left; the industry tiles are sized so the card is the visible artwork).

  python tests/edge_alignment.py _site                      built site folder (served as https://abs-training.com)
  python tests/edge_alignment.py https://abs-training.com   the live site
  Options: --channel msedge (default: Playwright's Chromium), --axe path/to/axe.min.js (scan each page at 1440),
           --shots folder [--guides] (full-page screenshots at 1440 and 1920 with the two edges drawn), --verbose
Needs: pip install playwright && python -m playwright install chromium
"""
import sys, os, json, mimetypes
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36 Edg/130.0.0.0"
B = "https://abs-training.com"
def opt(name):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None
SRC = sys.argv[1]
SHOTS = opt('--shots')
GUIDES = '--guides' in sys.argv and SHOTS
AXE = opt('--axe')
CHANNEL = opt('--channel')
PAD = 45 / 1950
TOL = 1.0
if SHOTS: os.makedirs(SHOTS, exist_ok=True)
results = []

def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    if not ok or '--verbose' in sys.argv:
        print(("PASS " if ok else "FAIL ") + name + (" - " + str(detail)[:300] if detail != "" else ""))

# (label, selector, sides): L = starts on the left edge, R = ends on the right edge
COMMON = [("footer columns", "footer .container > div:first-child", "L"),
          ("footer Support links (text)", "footer .container > div:first-child > div:last-child", "Rt"),
          ("footer legal row", "footer .container > div:nth-child(2)", "LR")]
PAGES = {
    "/": [("hero panel", ".glass-panel", "L"),
          ("Setting The Standard artwork (visible frame)", "section[aria-labelledby='why-title'] img", "Lart"),
          ("Setting The Standard card", "section[aria-labelledby='why-title'] .container > div", "R"),
          ("Training by Industry first card", "section[aria-labelledby='industries-title'] li:first-child > a", "L"),
          ("Training by Industry last card", "section[aria-labelledby='industries-title'] li:last-child > a", "R"),
          ("Featured Courses heading", "#courses-title", "L"),
          ("Featured Courses cards", "section[aria-labelledby='courses-title'] .grid", "LR"),
          ("How Can We Help cards", "section[aria-labelledby='help-title'] ul", "LR"),
          ("newsletter band", "section[aria-labelledby='newsletter-title'] .rounded-xl", "LR")],
    "/courses/": [("breadcrumb", "nav[aria-label='Breadcrumb']", "L"),
                  ("results", "[data-results] ul", "LR"),
                  ("help box", "section[aria-labelledby='catalog-help-title'] .rounded-xl", "LR")],
    "/courses/tmsa-3-essentials/": [("breadcrumb", "nav[aria-label='Breadcrumb']", "L"),
                                    ("About this Course", "#about-title", "L"),
                                    ("Upcoming Classes sidebar", "#dates", "R")],
    "/contact/": [("breadcrumb", "nav[aria-label='Breadcrumb']", "L"),
                  ("form card", "section[aria-labelledby='form-title']", "L"),
                  ("sidebar", "main .grid > :last-child", "R")],
    "/privacy/": [("breadcrumb", "nav[aria-label='Breadcrumb']", "L"), ("policy text", "main .space-y-12", "L")],
    "/cookie-policy/": [("breadcrumb", "nav[aria-label='Breadcrumb']", "L"), ("policy text", "main .space-y-12", "L")],
    "/contact/thank-you/": [("breadcrumb", "nav[aria-label='Breadcrumb']", "L"),
                            ("While You Wait card", "section[aria-labelledby='next-title']", "LR")],
    "/newsroom/": [("breadcrumb", "nav[aria-label='Breadcrumb']", "L"), ("Latest News heading", "#news-title", "L"),
                   ("news widget area", "[data-newsroom]", "LR")],
}
WIDTHS = [1024, 1280, 1440, 1920, 2560]

JS = """([pad, blocks]) => {
  const c = document.querySelector('main .container');
  const cs = getComputedStyle(c), cb = c.getBoundingClientRect();
  const L = cb.left + parseFloat(cs.paddingLeft), R = cb.right - parseFloat(cs.paddingRight);
  const vis = e => e && e.getBoundingClientRect().width > 0;
  const img = document.querySelector('nav a[aria-label*="home"] img').getBoundingClientRect();
  const fimg = document.querySelector('footer a[aria-label*="home"] img').getBoundingClientRect();
  const login = [...document.querySelectorAll('nav a.btn')].find(vis).getBoundingClientRect();
  const navBlocks = [...document.querySelectorAll('nav[aria-label="Primary navigation"] > div:first-child a, nav[aria-label="Primary navigation"] > div:first-child button')].filter(vis).map(e => e.getBoundingClientRect().right);
  // The universal bar above the header ends on the same right edge (its last link, ABS Wavesight)
  const ub = [...document.querySelectorAll('body > [data-universal-nav] a')].filter(vis);
  const rows = [['logo artwork', img.left + img.width * pad, null, 'L'], ['Log In outline', null, login.right, 'R'],
                ['universal bar right edge', null, ub.length ? ub[ub.length - 1].getBoundingClientRect().right : null, ub.length ? 'R' : 'missing'],
                ['header right-most item', null, Math.max(...navBlocks), 'R'], ['footer logo artwork', fimg.left + fimg.width * pad, null, 'L']];
  for (const [label, sel, sides] of blocks) {
    const e = [...document.querySelectorAll(sel)].find(vis);
    if (!e) { rows.push([label, null, null, 'missing']); continue; }
    let b = e.getBoundingClientRect();
    if (sides === 'Lart') b = { left: b.left + b.width * 0.0621, right: b.right };  // white space left of the frame
    if (sides === 'Rt') {  // where the text itself ends, not its box
      let l = 1e9, r = -1e9; const tw = document.createTreeWalker(e, NodeFilter.SHOW_TEXT);
      while (tw.nextNode()) { const n = tw.currentNode; if (!n.textContent.trim() || n.parentElement.closest('.sr-only')) continue;
        const rg = document.createRange(); rg.selectNodeContents(n); for (const q of rg.getClientRects()) { l = Math.min(l, q.left); r = Math.max(r, q.right); } }
      b = { left: l, right: r };
    }
    rows.push([label, b.left, b.right, sides]);
  }
  return { L, R, rows, scrollX: document.documentElement.scrollWidth - document.documentElement.clientWidth };
}"""

def serve(route):
    path = urlparse(route.request.url).path
    f = os.path.join(SRC, path.lstrip("/").replace("/", os.sep))
    if os.path.isdir(f): f = os.path.join(f, "index.html")
    if not os.path.isfile(f): return route.fulfill(status=404, body="not found")
    route.fulfill(status=200, body=open(f, "rb").read(), content_type=mimetypes.guess_type(f)[0] or "text/html")

GUIDE_JS = """([L, R]) => { const h = document.documentElement.scrollHeight;
  for (const x of [L, R]) { const d = document.createElement('div');
    d.style.cssText = `position:absolute;top:0;left:${x - 0.5 + scrollX}px;width:1px;height:${h}px;background:#FF00C8;z-index:2147483647;pointer-events:none`;
    document.body.appendChild(d); } }"""

table = []
with sync_playwright() as p:
    br = p.chromium.launch(ignore_default_args=["--hide-scrollbars"], **({"channel": CHANNEL} if CHANNEL else {}))
    for w in WIDTHS:
        ctx = br.new_context(viewport={"width": w, "height": 1000}, user_agent=UA)
        ctx.add_init_script("localStorage.setItem('abs_consent_v1', JSON.stringify({analytics:false, ads:false, ts:Date.now()}));")
        ctx.route("**/googletagmanager.com/**", lambda r: r.abort())
        if not SRC.startswith("http"): ctx.route(B + "/**", serve)
        pg = ctx.new_page()
        for path, blocks in PAGES.items():
            # Fonts and the Tailwind CDN can be slow on CI runners: wait for the page itself, retrying once
            for attempt in (1, 2):
                try:
                    pg.goto((SRC if SRC.startswith("http") else B) + path, wait_until="domcontentloaded", timeout=60000)
                    pg.wait_for_function("window.tailwind && document.querySelector('main .container') && getComputedStyle(document.querySelector('main .container')).marginLeft !== ''", timeout=60000)
                    try:
                        pg.wait_for_load_state("load", timeout=30000)
                    except Exception:
                        pass  # a slow font or image is fine; layout is measured after the wait below
                    break
                except Exception:
                    if attempt == 2: raise
            if path == "/courses/":
                pg.wait_for_function("document.querySelector('[data-results] ul')", timeout=20000)
            pg.wait_for_timeout(1800)
            m = pg.evaluate(JS, [PAD, blocks + COMMON])
            check("%d %s no sideways scroll" % (w, path), m["scrollX"] <= 0, m["scrollX"])
            for label, l, r, sides in m["rows"]:
                if sides == 'missing':
                    check("%d %s %s present" % (w, path, label), False); continue
                dl = None if l is None else l - m["L"]
                dr = None if r is None else r - m["R"]
                table.append((w, path, label, None if l is None else round(l, 2), None if r is None else round(r, 2), round(m["L"], 2), round(m["R"], 2)))
                if 'L' in sides: check("%d %s %s left edge" % (w, path, label), abs(dl) <= TOL, round(dl, 2))
                if 'R' in sides: check("%d %s %s right edge" % (w, path, label), abs(dr) <= TOL, round(dr, 2))
            # focus ring of the logo link stays on screen and inside the header
            ring = pg.evaluate("(() => { const a = document.querySelector('nav a[aria-label*=\"home\"]'); a.focus(); const b = a.getBoundingClientRect(); return [b.left - 4, getComputedStyle(a).boxShadow !== 'none' || getComputedStyle(a).outlineStyle !== 'none']; })()")
            check("%d %s logo focus ring visible, not clipped" % (w, path), ring[0] >= 0 and ring[1], ring)
            if w == 1440 and AXE:
                pg.add_script_tag(path=AXE)
                v = pg.evaluate("axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}}).then(r => r.violations.map(x => [x.id, x.nodes.length]))")
                check("%d %s axe clean" % (w, path), not v, v)
            if GUIDES and w in (1440, 1920) and path in ("/", "/courses/", "/courses/tmsa-3-essentials/"):
                pg.evaluate("document.activeElement && document.activeElement.blur(); window.scrollTo(0, 0)")
                pg.evaluate(GUIDE_JS, [m["L"], m["R"]])
                name = {"/": "home", "/courses/": "catalog", "/courses/tmsa-3-essentials/": "course"}[path]
                pg.screenshot(path=os.path.join(SHOTS, "%s-%d.png" % (name, w)), full_page=True)
        # Setting The Standard text column stays readable at 1024 (sideways card)
        if w == 1024:
            pg.goto((SRC if SRC.startswith("http") else B) + "/"); pg.wait_for_timeout(1200)
            tw = pg.evaluate("document.getElementById('why-title').getBoundingClientRect().width")
            check("1024 Setting The Standard text column readable (>= 320px)", tw >= 320, tw)
        ctx.close()
    br.close()
if SHOTS: json.dump(table, open(os.path.join(SHOTS, "edges.json"), "w"), indent=0)
passed = sum(ok for _, ok, _ in results)
print("Edge alignment: %d / %d checks passed" % (passed, len(results)))
sys.exit(0 if passed == len(results) else 1)
