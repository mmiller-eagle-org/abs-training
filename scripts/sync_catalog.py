#!/usr/bin/env python3
"""Snapshot every course in the ABS Training portal (Seertech) catalog into this site.

Writes _data/catalog.json and one page per course in _courses/. Every course page comes from here:
an existing page (matched by course_id) keeps its file name and URL and is rewritten from the portal,
a new portal course gets a new page, and a course removed from the portal loses its page. Which
courses the home page features is set separately in _data/featured.yml.

The portal's course detail pages do not allow other sites to read them in the browser, so this
runs on a schedule (.github/workflows/sync-catalog.yml) and commits the result. Standard library
only. The portal firewall blocks non-browser user agents, so requests send a desktop browser's.

Each course's portal image is copied into assets/images/courses/ (<course id>.jpg at 800x400 and
<course id>-400.jpg at 400x200) so the site doesn't load images from the portal. An image is downloaded
again only when its portal URL changes. Images need Pillow (pip install Pillow); without it, or if a
download fails, the course keeps its previous image and the text sync carries on.

Usage:
  python scripts/sync_catalog.py                fetch, then update _data/catalog.json, _courses/ and the images
  python scripts/sync_catalog.py --check        fetch and validate only; writes nothing
  python scripts/sync_catalog.py --images-only  no text fetch: copy images for the courses already in
                                                _data/catalog.json and rewrite their pages

Exit codes: 0 = done (changed or not), 1 = portal problem or failed safety check (nothing written).
"""
import argparse
import html
import http.cookiejar
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_FILE = os.path.join(ROOT, '_data', 'catalog.json')
COURSES_DIR = os.path.join(ROOT, '_courses')
IMAGES_DIR = os.path.join(ROOT, 'assets', 'images', 'courses')
IMAGES_URL = '/assets/images/courses/'
# Saved sizes: the 2:1 page/card image and a small copy for phones and narrow cards
IMAGE_SIZES = ((800, 400, ''), (400, 200, '-400'))
IMAGE_QUALITY = 78
# Portal images outside this width:height range are logos or banners, not course photos
IMAGE_RATIO_RANGE = (1.4, 2.8)
IMAGE_MIN_WIDTH = 400

PORTAL = 'https://portal.abs-training.com'
CATALOG_URL = PORTAL + '/catalog/abs/region/gl/lang/en-us/'
SEARCH_URL = (PORTAL + '/learn-generic/v1/widgets/LMT_BROWSE_SEARCH_PARAMETER_JSON_WIDGET_OUT/?session_id={sid}'
              '&in_current_module=CLMSBROWSEV2.PRMAIN&in_save_modu_code=CLMSBROWSEV2.PRMAIN'
              '&in_mimeHeader=application/json&in_param5=&in_widget_start={start}')
OFFERING_URL = (PORTAL + '/lmt/!clmsCatalogDetails.prMain?site=abs&in_region=gl&in_language_identifier=en-us'
                '&in_offeringId={oid}')
# A learning path's public page on the portal (the link CatalogOut gives as courseDetailsURL)
LEARNING_PATH_URL = (PORTAL + '/lmt/clmsLearningPathDetails.prMain?site=abs&in_region=gl&in_learningPathId={cid}'
                     '&in_language_identifier=en')
OFFERINGS_FEED = (PORTAL + '/ws/report/out/abs/CatalogObjectOfferingsOut?offset=1&limit=50&date_from=%25'
                  '&available_only=Y&content_object_id={cid}&p_region=gl&location=%25&offering_language=%25')
# The public all-courses report (also read live by assets/js/course-catalog.js); checked for a Market Sector column
CATALOG_OUT = PORTAL + '/ws/report/out/abs/CatalogOut?offset=1&limit=100&p_region=gl'
USER_AGENT = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
              'Chrome/130.0.0.0 Safari/537.36 Edg/130.0.0.0')

# Safety checks: a portal outage or a broken page must not wipe out the site's courses
MIN_COURSES = 20
MIN_SHARE_OF_PREVIOUS = 0.8
MAX_FAILED_SHARE = 0.2
REQUEST_PAUSE = 0.25

# ---------------------------------------------------------------------------------------------
# Topic tags. The tag is the label on catalog cards and the eyebrow on course pages. First match
# wins: title words, then the portal's skills, then its categories. Edit this list to change how
# courses are labeled.
# ---------------------------------------------------------------------------------------------
TAG_RULES = [
    ('title', r'\bauditor\b|\baudit(ing)?\b', 'Auditing'),
    ('title', r'train the trainer', 'Instructor Training'),
    ('title', r'incident investigation|root cause', 'Safety'),
    ('title', r'\bFPSO|\bFSO|offshore|\bMODU|floating|submersible', 'Offshore'),
    ('title', r'gas carrier|natural gas liquids|CO2 carrier', 'Gas Carriers'),
    ('title', r'tanker|terminal management', 'Tankers'),
    ('title', r'hazardous area', 'Hazardous Areas'),
    ('title', r'marine fuel|LNG|methanol|ammonia', 'Marine Fuels'),
    ('title', r'classification|statutory survey', 'Classification'),
    ('title', r'\bhull\b|drydock|structural', 'Hull and Structures'),
    ('title', r'welding|metallurgy|non-?destructive', 'Materials and Welding'),
    ('title', r'electrical|batter(y|ies)|automation|propulsion|powertrain|vibration|machinery|outfitting',
     'Engineering'),
    ('title', r'\bISPS\b|security officer', 'Maritime Security'),
    ('title', r'\bMLC\b|labour convention', 'Maritime Labour'),
    ('title', r'MARPOL|SOLAS|hazardous materials|\bIHM\b|\bDPA\b|\bISM\b', 'Maritime'),
    ('title', r'crisis|emergency|risk|safety', 'Safety'),
    ('skill', r'auditing', 'Auditing'),
    ('skill', r'marine fuel', 'Marine Fuels'),
    ('skill', r'electrical|propulsion|marine engineering', 'Engineering'),
    ('skill', r'structural', 'Hull and Structures'),
    ('skill', r'survey', 'Classification'),
    ('skill', r'incident|process safety|human factors', 'Safety'),
    ('category', r'classification', 'Classification'),
    ('category', r'regulations', 'Maritime'),
    ('category', r'safety', 'Safety'),
    ('category', r'leadership', 'Leadership'),
    ('category', r'technical', 'Engineering'),
]
DEFAULT_TAG = 'Maritime'

NUMBER_WORDS = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8,
                'nine': 9, 'ten': 10, 'half': 0.5}


# ------------------------------------------------------------------------------------- HTTP
class Portal:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.session = None
        self.facets = []

    def get(self, url, referer=None, xhr=False, tries=4):
        headers = {'User-Agent': USER_AGENT, 'Accept-Language': 'en-US,en;q=0.9'}
        if referer:
            headers['Referer'] = referer
        if xhr:
            headers['X-Requested-With'] = 'XMLHttpRequest'
            headers['Accept'] = 'application/json, text/javascript, */*; q=0.01'
        for attempt in range(tries):
            try:
                time.sleep(REQUEST_PAUSE)
                with self.opener.open(urllib.request.Request(url, headers=headers), timeout=40) as r:
                    return r.read().decode('utf-8', 'replace')
            except Exception:
                if attempt == tries - 1:
                    raise
                time.sleep(3 * (attempt + 1))

    def get_bytes(self, url, tries=3):
        headers = {'User-Agent': USER_AGENT, 'Referer': CATALOG_URL}
        for attempt in range(tries):
            try:
                time.sleep(REQUEST_PAUSE)
                with self.opener.open(urllib.request.Request(url, headers=headers), timeout=40) as r:
                    return r.read()
            except Exception:
                if attempt == tries - 1:
                    raise
                time.sleep(3 * (attempt + 1))

    def start(self):
        page = self.get(CATALOG_URL)
        m = re.search(r'session_id=(\w+)', page)
        if not m:
            raise RuntimeError('No anonymous session id on the portal catalog page')
        self.session = m.group(1)

    def search_results(self):
        results, start, total = [], 1, None
        while True:
            data = json.loads(self.get(SEARCH_URL.format(sid=self.session, start=start), referer=CATALOG_URL, xhr=True))
            batch = data.get('results') or []
            more = data['data']['metadata'].get('moreResultsData') or {}
            if start == 1:
                self.facets = (data['data']['metadata'].get('facetContainer') or {}).get('facets') or []
            total = int(more.get('total') or 0)
            results.extend(batch)
            if not batch or len(results) >= total or start > 2000:
                break
            start = int(more.get('nWidgetStart') or start + len(batch))
        return results, total


# ----------------------------------------------------------------------------------- HTML text
class TextExtractor(HTMLParser):
    """Turns a fragment of portal HTML into paragraphs and list items (plain text only)."""

    BLOCKS = {'p', 'div', 'br', 'section', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'tr', 'table', 'ul', 'ol'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paragraphs, self.items, self.buf, self.in_li = [], [], [], 0

    def flush(self):
        text = clean(''.join(self.buf))
        self.buf = []
        if not text:
            return
        (self.items if self.in_li else self.paragraphs).append(text)

    def handle_starttag(self, tag, attrs):
        if tag == 'li':
            self.flush()
            self.in_li += 1
        elif tag in self.BLOCKS:
            self.flush()

    def handle_endtag(self, tag):
        if tag == 'li':
            self.flush()
            self.in_li = max(0, self.in_li - 1)
        elif tag in self.BLOCKS:
            self.flush()

    def handle_data(self, data):
        self.buf.append(data)

    def close(self):
        super().close()
        self.flush()


class RichExtractor(HTMLParser):
    """Like TextExtractor, but also keeps links: each paragraph or list item comes back as
    (plain text, safe HTML, whether the whole paragraph is a link). Only http(s), mailto and tel links are kept
    (portal-relative links are made absolute); everything else, and all other markup, becomes plain escaped text."""

    BLOCKS = TextExtractor.BLOCKS

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paragraphs, self.items, self.in_li = [], [], 0
        self.text, self.html, self.link, self.link_text = [], [], None, []

    def flush(self):
        if self.link is not None:
            self.close_link()
        text = clean(''.join(self.text))
        markup = re.sub(r'\s+', ' ', ''.join(self.html)).strip()
        only_link = bool(text) and markup.startswith('<a ') and markup.endswith('</a>') and markup.count('<a ') == 1
        self.text, self.html = [], []
        if text:
            (self.items if self.in_li else self.paragraphs).append((text, markup, only_link))

    def open_link(self, href):
        href = html.unescape(href or '').strip()
        if href and not re.match(r'^[a-z][a-z0-9+.-]*:', href, re.I):
            href = urllib.parse.urljoin(PORTAL + '/lmt/', href)
        scheme = urllib.parse.urlsplit(href).scheme.lower()
        self.link = href if scheme in ('http', 'https', 'mailto', 'tel') else ''
        self.link_text = []

    def close_link(self):
        href, inner = self.link, ''.join(self.link_text)
        self.link, self.link_text = None, []
        if not clean(inner):
            self.html.append(inner)
            return
        if not href:
            self.html.append(inner)
            return
        attrs = ' href="%s"' % html.escape(href, quote=True)
        note = ''
        external = urllib.parse.urlsplit(href).scheme in ('http', 'https') and urllib.parse.urlsplit(href).hostname not in ('abs-training.com', 'www.abs-training.com')
        if external:
            attrs += ' target="_blank" rel="noopener noreferrer"'
            note = '<span class="sr-only"> (opens in a new tab)</span>'
        self.html.append('<a%s>%s%s</a>' % (attrs, inner.strip(), note))

    def handle_starttag(self, tag, attrs):
        if tag == 'li':
            self.flush()
            self.in_li += 1
        elif tag in self.BLOCKS:
            self.flush()
        elif tag == 'a':
            if self.link is not None:
                self.close_link()
            self.open_link(dict(attrs).get('href'))

    def handle_endtag(self, tag):
        if tag == 'li':
            self.flush()
            self.in_li = max(0, self.in_li - 1)
        elif tag in self.BLOCKS:
            self.flush()
        elif tag == 'a' and self.link is not None:
            self.close_link()

    def handle_data(self, data):
        self.text.append(data)
        piece = html.escape(clean_inline(data), quote=False)
        (self.link_text if self.link is not None else self.html).append(piece)

    def close(self):
        super().close()
        self.flush()


def clean_inline(text):
    """clean() for a piece of a paragraph: same character fixes, but spaces at the ends are kept (collapsed)."""
    text = (text or '').replace('\u00a0', ' ').replace('\ufffd', '')
    text = re.sub(r'[\u200b\u200e\u200f\ufeff]', '', text)
    return re.sub(r'\s+', ' ', text)


def fragment_rich(fragment):
    parser = RichExtractor()
    parser.feed(fragment or '')
    parser.close()
    return parser.paragraphs


def clean(text):
    text = html.unescape(text or '').replace('\u00a0', ' ').replace('\ufffd', '')
    text = re.sub(r'[\u200b\u200e\u200f\ufeff]', '', text)
    return re.sub(r'\s+', ' ', text).strip()


def fragment_text(fragment):
    parser = TextExtractor()
    parser.feed(fragment or '')
    parser.close()
    return parser.paragraphs, parser.items


def sections(page):
    """Description, Objectives, Audience and any other headed sections on a portal details page."""
    found = {}
    for m in re.finditer(r'<section class="course-details__description">\s*<h2>(.*?)</h2>(.*?)</section>', page, re.S):
        name = clean(re.sub(r'<[^>]+>', '', m.group(1)))
        if name and name not in found:
            found[name] = m.group(2)
    return found


def first(pattern, text, flags=re.S):
    m = re.search(pattern, text or '', flags)
    return clean(re.sub(r'<[^>]+>', ' ', m.group(1))) if m else ''


# ------------------------------------------------------------------------------- normalizing
def duration_text(raw):
    """"Three-Day" -> "3 days", "one-Hour" -> "1 hour"; anything unusual is kept as written."""
    raw = clean(raw).strip(' -')
    m = re.match(r'^([A-Za-z]+|\d+(?:\.\d+)?)[\s-]+(day|hour|week|minute)s?$', raw, re.I)
    if not m:
        return raw
    word = m.group(1).lower()
    n = NUMBER_WORDS.get(word)
    if n is None:
        try:
            n = float(word)
        except ValueError:
            return raw
    n = int(n) if float(n).is_integer() else n
    unit = m.group(2).lower()
    return '%s %s%s' % (n, unit, '' if n == 1 else 's')


def split_sentences(items):
    """Portal lists sometimes hold two objectives in one item: "Describe X. Apply Y." """
    out = []
    for item in items:
        parts = [p.strip() for p in re.split(r'(?<=[a-z)]{3}\.)\s+(?=[A-Z][a-z])', item) if p.strip()]
        out.extend(parts if len(parts) > 1 and all(len(p) >= 15 for p in parts) else [item])
    return out


def objectives_list(fragment):
    paragraphs, items = fragment_text(fragment)
    if items:
        return split_sentences([i for i in items if i])
    text = ' '.join(paragraphs)
    text = re.sub(r'^(upon completion[^:]*|participants will[^:]*|you will[^:]*|by the end[^:]*):\s*', '', text, flags=re.I)
    parts = [p.strip(' .') for p in re.split(r';\s*', text) if p.strip(' .')]
    if len(parts) > 1:
        return [p[0].upper() + p[1:] + '.' for p in parts]
    sentences = split_sentences([text]) if text else []
    if len(sentences) > 1 and all(len(s) < 200 for s in sentences):
        return sentences
    return [text] if text else []


def sentence_case_item(text):
    text = text.strip()
    return text if re.search(r'[.!?)]$', text) else text + '.'


def summary_of(paragraphs, limit=200):
    """A complete one or two sentence summary for cards and the page hero, taken from the description."""
    text = ' '.join(paragraphs)
    sentences = re.split(r'(?<=[.!?])\s+(?=[A-Z])', text)
    summary = sentences[0] if sentences else ''
    # A short opener ("Chart a course for safety and compliance!") reads better with the next sentence
    if len(summary) < 70 and len(sentences) > 1 and len(summary) + 1 + len(sentences[1]) <= limit:
        summary += ' ' + sentences[1]
    # A very long opener: use a shorter sentence that describes the course, else keep the whole sentence.
    # Summaries are never cut off mid-sentence.
    if len(summary) > limit:
        for s in sentences[1:3]:
            if len(s) <= limit and re.match(r'^(Participants|In this|This [\w-]*\s*course|You will|The course)\b', s):
                return s
    return summary


SECTOR_GROUP = re.compile(r'market\s*sector|industr', re.I)
SECTOR_PREFIX = re.compile(r'^(?:market\s*sector|industry)\s*:\s*(.+)$', re.I)


def course_categories(widget):
    """Splits the portal's category list into categories, skills and market sectors.

    The portal lists top-level entries (class "parent") with their sub-entries ("child-1", ...) right
    after them, for example: Safety, Security and Risk / Search by Skill / > Incident Investigation.
    Sub-entries of a Market Sector (or Industry) group, or entries written as "Market Sector: Marine",
    are market sectors; other sub-entries are skills. The group headings themselves are left out.
    """
    categories, skills, sectors = [], [], []
    group = ''
    for level, raw in re.findall(r'<p class="(parent|child-\d+)"[^>]*>(.*?)</p>', widget, re.S):
        text = clean(raw)
        if not text:
            continue
        prefixed = SECTOR_PREFIX.match(text)
        if prefixed:
            sectors.append(prefixed.group(1).strip())
        elif level == 'parent':
            group = text
            if text.lower() != 'search by skill' and not SECTOR_GROUP.search(text):
                categories.append(text)
        elif SECTOR_GROUP.search(group):
            sectors.append(text)
        else:
            skills.append(text)
    return categories, skills, list(dict.fromkeys(sectors))


# ---------------------------------------------------------------------------------- market sector
# Which Seertech attribute holds a course's Market Sector (_data/market_sector.yml), and the names each industry in
# _data/industries.yml accepts (portal_names plus its label). Read without a YAML library (the workflow installs only Pillow).
def read_market_sector_settings():
    cfg = {'name': 'MarketSector', 'id': '225723077', 'label': 'Market Sector',
           'ignore_name': 'Market_Sector', 'ignore_id': '225569412', 'industries': []}
    path = os.path.join(ROOT, '_data', 'market_sector.yml')
    if os.path.exists(path):
        section = ''
        for line in open(path, encoding='utf-8'):
            top = re.match(r'^(\w+):\s*(?:#.*)?$', line)
            if top:
                section = top.group(1)
                continue
            kv = re.match(r'^\s+(name|id|label):\s*["\']?([^"\'#\r\n]+?)["\']?\s*(?:#.*)?$', line)
            if kv and section in ('attribute', 'ignore'):
                cfg[kv.group(1) if section == 'attribute' else 'ignore_' + kv.group(1)] = kv.group(2).strip()
    for line in open(os.path.join(ROOT, '_data', 'industries.yml'), encoding='utf-8'):
        m = re.match(r'^\s+- id:\s*(\S+)', line)
        if m:
            cfg['industries'].append({'id': m.group(1), 'label': '', 'names': []})
            continue
        if not cfg['industries']:
            continue
        industry = cfg['industries'][-1]
        m = re.match(r'^\s+label:\s*["\']?(.+?)["\']?\s*$', line)
        if m and not industry['label']:
            industry['label'] = m.group(1)
        m = re.match(r'^\s+portal_names:\s*\[(.*)\]', line)
        if m:
            industry['names'] = [n.strip().strip('"\'') for n in m.group(1).split(',') if n.strip()]
    for industry in cfg['industries']:
        if industry['label'] and industry['label'] not in industry['names']:
            industry['names'].append(industry['label'])
    return cfg


def sector_norm(text):
    """Compares sector names loosely: "Oil & Gas" = "oil and gas", "Market_Sector" = "market sector"."""
    return re.sub(r'[^a-z0-9]+', ' ', str(text or '').lower().replace('&', ' and ')).strip()


def sector_match(name, cfg):
    """How well a field, column, facet or attribute name matches the MarketSector attribute: 3 its id (225723077),
    2 its name (MarketSector, marketSector, market_sector) or display label, 1 any other name containing "sector" or
    "industry", 0 no match. The user attribute Market_Sector (225569412) never matches."""
    name = str(name or '').strip()
    if not name or cfg['ignore_id'] in name or name == cfg['ignore_name']:
        return 0
    if cfg['id'] in name:
        return 3
    squashed = sector_norm(name).replace(' ', '')
    if squashed in (sector_norm(cfg['name']).replace(' ', ''), sector_norm(cfg['label']).replace(' ', '')):
        return 2
    return 1 if re.search(r'sector|industr', name, re.I) else 0


def sector_values(value):
    """A Market Sector value as a list: "Marine, Offshore", "Marine; Offshore", "Marine | Offshore", a list, or
    objects such as {"name": "Marine"}."""
    if value is None:
        return []
    if isinstance(value, dict):
        value = value.get('value') or value.get('name') or value.get('label') or value.get('text') or ''
    if isinstance(value, (list, tuple)):
        out = []
        for v in value:
            out.extend(sector_values(v))
        return list(dict.fromkeys(out))
    return list(dict.fromkeys(v.strip() for v in re.split(r'[,;|]', clean(str(value))) if v.strip()))


def map_sectors(values, cfg):
    """Industry labels (in _data/industries.yml order) for portal values, and the values that match no industry
    (reported, never guessed)."""
    labels, unmapped = set(), []
    for v in values:
        hits = [i['label'] for i in cfg['industries'] if sector_norm(v) in {sector_norm(n) for n in i['names']}]
        labels.update(hits)
        if not hits:
            unmapped.append(v)
    return [i['label'] for i in cfg['industries'] if i['label'] in labels], unmapped


def feed_sectors(items, cfg):
    """(a) A Market Sector column on the public CatalogOut report: ({course id: values}, column name, match score)."""
    keys = sorted({k for i in items for k in i})
    best = max(keys, key=lambda k: sector_match(k, cfg), default='')
    score = sector_match(best, cfg)
    if not score:
        return {}, '', 0
    out = {}
    for i in items:
        values = sector_values(i.get(best))
        if values:
            out[str(i.get('courseId'))] = values
    return out, best, score


def facet_sectors(facets, cfg):
    """(b) A Market Sector facet on the portal's catalog search: (facet name, [(value, course count)], match score)."""
    best, score = None, 0
    for f in facets or []:
        for n in ((f.get('facetName') or {}).get('value'), f.get('trackingName')):
            s = sector_match(n, cfg)
            if s > score:
                best, score = f, s
    if not best:
        return '', [], 0
    values = [(v.get('name') or (v.get('facetValueName') or {}).get('value') or '', v.get('count'))
              for v in best.get('values') or []]
    return (best.get('facetName') or {}).get('value') or best.get('trackingName'), values, score


def attribute_sectors(fragment, cfg):
    """(b)/(c) Market Sector shown in portal HTML: an attribute written like the SKU in the content attributes widget,
    <span class="MarketSector"><label>Market Sector</label>Marine, Offshore</span>, or as "Market Sector: Marine" text.
    The attribute's name or id in a class/id wins over the display label "Market Sector", which the user attribute
    Market_Sector shares. Returns (values, what matched, match score)."""
    best = ([], '', 0)
    for attrs, label, value in re.findall(r'<(?:span|div|li|p|dd)\b([^>]*)>\s*<label[^>]*>(.*?)</label>(.*?)</(?:span|div|li|p|dd)>',
                                         fragment or '', re.S):
        idents = re.findall(r'(?:class|id|data-[\w-]+)="([^"]*)"', attrs)
        words = [w for ident in idents for w in ident.split()]
        if any(cfg['ignore_id'] in w or w == cfg['ignore_name'] for w in words):
            continue
        ident_score = max([sector_match(w, cfg) for w in words] or [0])
        label_score = sector_match(clean(label), cfg)
        score = ident_score + 1 if ident_score >= 2 else max(ident_score, label_score)
        values = sector_values(re.sub(r'<[^>]+>', ',', value))
        if score > best[2] and values:
            best = (values, 'attribute ' + (' '.join(words) or clean(label)), score)
    if not best[2]:
        m = re.search(r'Market\s*Sector\s*:\s*([^<\r\n]+)', re.sub(r'<(?!/?label)[^>]+>', ' ', fragment or ''), re.I)
        if m:
            best = (sector_values(m.group(1)), 'text "Market Sector:"', 2)
    return best


def result_sectors(result, cfg):
    """(b) Market Sector on a course's portal search result: a field of the result, or shown in its card text."""
    for key in sorted(result):
        if sector_match(key, cfg) and isinstance(result[key], (str, list)):
            values = sector_values(result[key])
            if values:
                return values, 'field ' + key, sector_match(key, cfg)
    text = ' '.join(x.get('html') or '' for k in ('metadata1', 'metadata2', 'metadata3')
                    for x in result.get(k) or [] if isinstance(x, dict))
    return attribute_sectors(text, cfg)


MARKET_SECTOR = read_market_sector_settings()
MATCH_KIND = {3: 'attribute id %s' % MARKET_SECTOR['id'], 2: 'attribute name %s' % MARKET_SECTOR['name'],
              1: 'a generic sector/industry name'}


def market_sector_report(courses, cfg, sources):
    """The sync log's Market Sector line: where it was found, how many courses are tagged, values that map to no industry."""
    tagged = sum(1 for c in courses if c.get('market_sectors'))
    unmapped = sorted({v for c in courses for v in c.get('market_sector_unmapped') or []})
    if not sources:
        return ('Market Sector: not found in any public source (checked CatalogOut columns, portal search facets and '
                'results, course details attributes and categories); industries come from _data/industries.yml')
    return 'Market Sector: detected in %s; %d of %d courses tagged; unmapped values: %s' % (
        '; '.join(sorted(sources)), tagged, len(courses), ', '.join(unmapped) or 'none')


def pick_tag(title, skills, categories):
    for kind, pattern, tag in TAG_RULES:
        values = {'title': [title], 'skill': skills, 'category': categories}[kind]
        if any(re.search(pattern, v, re.I) for v in values):
            return tag
    return DEFAULT_TAG


def format_labels():
    """Format id -> label from _data/formats.yml (a simple list of "- id:" blocks with "label:" lines)."""
    labels = {'virtual': 'Virtual Class', 'classroom': 'Classroom', 'path': 'Learning Path', 'elearning': 'eLearning'}
    path = os.path.join(ROOT, '_data', 'formats.yml')
    if os.path.exists(path):
        current = None
        for line in open(path, encoding='utf-8'):
            m = re.match(r'^\s*-\s*id:\s*["\']?([\w-]+)', line)
            if m:
                current = m.group(1)
                continue
            m = re.match(r'^\s*label:\s*["\']?(.*?)["\']?\s*$', line)
            if m and current:
                labels[current] = m.group(1)
    return labels


FORMAT_LABELS = format_labels()


def is_learning_path(pictogram, label):
    """Seertech marks learning paths with the learning-path pictogram ("Learning Path"); the older channel bundles too."""
    return pictogram in ('learning-path', 'channel') or bool(re.search(r'learning\s*path|channel', label, re.I))


def format_of(pictogram, label, offering_types):
    """The course's format label (_data/formats.yml): Virtual Class, Classroom, Classroom and Virtual Class (offered
    both ways), Learning Path, or eLearning (self-paced; none on the portal since December 2026)."""
    L = FORMAT_LABELS
    if is_learning_path(pictogram, label):
        return L['path']
    if pictogram in ('self-paced', 'assessment') or re.search(r'^online|e-?learning|self-paced', label, re.I):
        return L['elearning']
    kinds = set(offering_types)
    if pictogram == 'classroom' or re.search(r'classroom', label, re.I):
        kinds.add('C')
    if pictogram == 'virtual' and not kinds:
        kinds.add('W')
    if 'C' in kinds and 'W' in kinds:
        return '%s and %s' % (L['classroom'], L['virtual'])
    if 'C' in kinds:
        return L['classroom']
    return L['virtual']


def slugify(title):
    s = title.lower().replace('&', ' and ')
    s = re.sub(r'\(([^)]*)\)', r' \1 ', s)
    s = re.sub(r'[^a-z0-9]+', '-', s).strip('-')
    s = re.sub(r'^abs-', '', s)
    if len(s) > 80:
        s = s[:81].rsplit('-', 1)[0]
    return s or 'course'


# -------------------------------------------------------------------------------- fetching
def fetch_course(portal, result):
    cid, oid = str(result['cid']), str(result['oid'])
    details_url = urllib.parse.urljoin(PORTAL + '/lmt/', html.unescape(result.get('details_href') or ''))
    page = portal.get(details_url, referer=CATALOG_URL) if result.get('details_href') else ''
    if 'Error Message' in page[:3000] or 'No records found' in page:
        page = ''
    found = sections(page)
    learning_path = is_learning_path(result.get('pictogram') or '', first(r'class="label--type">(.*?)</span>', ' '.join(
        x.get('html') or '' for x in result.get('metadata1') or [])))
    # A learning path's page (clmsLearningPathDetails) keeps its description in its own block, followed by its courses
    if learning_path and 'Description' not in found:
        m = re.search(r'learning-path--outline__description.*?<h3[^>]*>.*?Description.*?</h3>\s*<div class="content[^"]*">(.*?)</div>',
                      page, re.S)
        if m:
            found['Description'] = m.group(1)

    # Online courses and bundles keep their description on the offering's page
    offering_page = ''
    if 'Description' not in found and oid:
        offering_page = portal.get(OFFERING_URL.format(oid=oid), referer=CATALOG_URL)
        for k, v in sections(offering_page).items():
            found.setdefault(k, v)

    source = page or offering_page
    widgets = {}
    for m in re.finditer(r'"ajaxUrl":"(clmswidget\.prMain[^"]+)"', source):
        url = html.unescape(m.group(1))
        name = re.search(r'in_rptName=(\w+)', url)
        if name and name.group(1) in ('LMT_WIDGET_CONTENT_ATTRIBUTES', 'LMT_WIDGET_COURSE_CATEGORIES'):
            try:
                widgets[name.group(1)] = portal.get(PORTAL + '/lmt/' + url, referer=details_url, xhr=True)
            except Exception:
                widgets[name.group(1)] = ''

    categories, skills, market_sectors = course_categories(widgets.get('LMT_WIDGET_COURSE_CATEGORIES', ''))
    code = first(r'<label>SKU</label>(.*?)</span>', widgets.get('LMT_WIDGET_CONTENT_ATTRIBUTES', ''))
    # Market Sector, wherever the portal shows it publicly (main() adds a CatalogOut column and maps the values)
    sector_sources = ['course categories group'] if market_sectors else []
    for where, (values, what, score) in (
            ('course details content attributes', attribute_sectors(widgets.get('LMT_WIDGET_CONTENT_ATTRIBUTES', ''), MARKET_SECTOR)),
            ('portal search result', result_sectors(result, MARKET_SECTOR))):
        if values:
            market_sectors = list(dict.fromkeys(market_sectors + values))
            sector_sources.append('%s %s (%s)' % (where, what, MATCH_KIND[score]))

    offering_types = []
    try:
        feed = json.loads(portal.get(OFFERINGS_FEED.format(cid=cid)))
        offering_types = [o.get('offeringType') for o in feed.get('items') or [] if o.get('offeringType') in ('C', 'W')]
    except Exception:
        pass

    meta1 = ' '.join(x.get('html') or '' for x in result.get('metadata1') or [])
    meta3 = ' '.join(x.get('html') or '' for x in result.get('metadata3') or [])
    label = first(r'class="label--type">(.*?)</span>', meta1)
    duration_raw = first(r'class="duration">(.*?)</span>', meta3) or first(r'class="duration">(.*?)</span>', source)
    if learning_path and not first(r'class="duration">(.*?)</span>', meta3):
        duration_raw = ''  # the page's durations belong to the courses in the path, not the path

    # Description paragraphs keep their links (description_html); the card summary skips paragraphs that are only a link
    # ("Click here to buy..."), so it describes the course
    rich = fragment_rich(found.pop('Description', ''))
    description = [p[0] for p in rich]
    description_html = [p[1] for p in rich] if any('<a ' in p[1] for p in rich) else []
    summary_source = [p[0] for p in rich if not p[2]] or description
    if not description:
        short = clean(re.sub(r'<[^>]+>', ' ', result.get('short_description') or ''))
        description = [short] if len(short) >= 40 and not short.endswith('...') else []
    objectives = [sentence_case_item(o) for o in objectives_list(found.pop('Objectives', ''))]
    audience_paragraphs, audience_items = fragment_text(found.pop('Audience', ''))
    audience = ' '.join(audience_paragraphs + audience_items)
    prerequisites_p, prerequisites_i = fragment_text(found.pop('Prerequisites', found.pop('Prerequisite', '')))
    other = {}
    for name, fragment in found.items():
        paragraphs, items = fragment_text(fragment)
        if paragraphs or items:
            other[name] = paragraphs + items

    image = first(r'course-details__detail">.*?<img[^>]*src="([^"]+)"', source)
    title = clean(result.get('name')) or first(r'<h1 class="title">(.*?)</h1>', source)
    return {
        'id': cid,
        'offering_id': oid if oid != cid else '',
        'title': title,
        'code': code,
        'format': format_of(result.get('pictogram') or '', label, offering_types),
        'duration': duration_text(duration_raw),
        'tag': pick_tag(title, skills, categories),
        'summary': summary_of(summary_source),
        'description': description,
        'description_html': description_html,
        'objectives': objectives,
        'audience': audience,
        'prerequisites': prerequisites_p + prerequisites_i,
        'other_sections': other,
        'categories': categories,
        'skills': skills,
        'market_sectors': market_sectors,
        'market_sector_sources': sector_sources,
        'price': first(r'class="cost">(.*?)</span>', meta1),
        'image': urllib.parse.urljoin(PORTAL, html.unescape(image)) if image else '',
        'portal_url': LEARNING_PATH_URL.format(cid=cid) if learning_path
        else OFFERING_URL.format(oid=oid) if result.get('pictogram') in ('self-paced', 'assessment') else '',
    }


# ----------------------------------------------------------------------------------------- images
def image_paths(cid):
    return [os.path.join(IMAGES_DIR, '%s%s.jpg' % (cid, suffix)) for _, _, suffix in IMAGE_SIZES]


def save_image(data, cid):
    """Crops the portal image to 2:1 around its center, saves the sizes in IMAGE_SIZES as JPEG and returns
    the site path, or '' when the image is a logo or banner rather than a course photo."""
    from PIL import Image, ImageOps
    import io
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    ratio = img.width / float(img.height)
    if img.width < IMAGE_MIN_WIDTH or not IMAGE_RATIO_RANGE[0] <= ratio <= IMAGE_RATIO_RANGE[1]:
        return ''
    if img.mode != 'RGB':
        background = Image.new('RGB', img.size, (255, 255, 255))
        background.paste(img, mask=img.convert('RGBA').split()[-1])
        img = background
    os.makedirs(IMAGES_DIR, exist_ok=True)
    for (w, h, _), path in zip(IMAGE_SIZES, image_paths(cid)):
        ImageOps.fit(img, (w, h), Image.LANCZOS).save(path, 'JPEG', quality=IMAGE_QUALITY, optimize=True,
                                                     progressive=True)
    return IMAGES_URL + cid + '.jpg'


def sync_images(portal, courses, previous):
    """Sets image_file on each course, downloading only new or changed portal images, then deletes image
    files that no course uses. Never raises: a course whose image can't be fetched keeps its old one."""
    try:
        import PIL  # noqa: F401
        have_pillow = True
    except ImportError:
        have_pillow = False
        print('WARNING: Pillow is not installed, so course images were not updated (pip install Pillow)')
    fetched = skipped = 0
    for c in courses:
        old = previous.get(c['id'], {})
        kept = old.get('image_file') if all(os.path.exists(p) for p in image_paths(c['id'])) else ''
        if not c.get('image'):
            c['image_file'] = ''
            continue
        if old.get('image') == c['image'] and (kept or old.get('image_skipped')):
            c['image_file'] = kept
            if old.get('image_skipped'):
                c['image_skipped'] = True
            continue
        c['image_file'] = kept
        if not have_pillow:
            continue
        try:
            c['image_file'] = save_image(portal.get_bytes(c['image']), c['id'])
            if c['image_file']:
                fetched += 1
            else:
                c['image_skipped'] = True
                skipped += 1
                print('NOTE: portal image for %s %s is a logo or banner; the site uses its default photo'
                      % (c['id'], c['title']))
        except Exception as e:
            print('WARNING: kept the previous image for %s %s (%s)' % (c['id'], c['title'], e))
    used = set()
    for c in courses:
        if c.get('image_file'):
            used.update(os.path.basename(p) for p in image_paths(c['id']))
    removed = []
    if os.path.isdir(IMAGES_DIR):
        for name in sorted(os.listdir(IMAGES_DIR)):
            if re.match(r'^\d+(-\d+)?\.jpg$', name) and name not in used:
                os.remove(os.path.join(IMAGES_DIR, name))
                removed.append(name)
    print('Images: %d courses with an image, %d downloaded, %d skipped as logos, %d files removed' % (
        sum(1 for c in courses if c.get('image_file')), fetched, skipped, len(removed)))


# --------------------------------------------------------------------------------- writing
def read_front_matter(path):
    text = open(path, encoding='utf-8').read()
    m = re.match(r'^---\r?\n(.*?)\r?\n---', text, re.S)
    fields = {}
    if m:
        for line in m.group(1).splitlines():
            k = re.match(r'^(\w+):\s*(.*)$', line)
            if k:
                fields[k.group(1)] = k.group(2).strip().strip('"')
    return fields


def existing_pages():
    """course_id -> file name for every page in _courses/. All of them belong to the sync: an existing page
    keeps its file name (and so its URL) and is rewritten from the portal."""
    pages = {}
    for name in sorted(os.listdir(COURSES_DIR)):
        if not name.endswith('.md'):
            continue
        cid = read_front_matter(os.path.join(COURSES_DIR, name)).get('course_id')
        if not cid:
            print('WARNING: %s has no course_id; left alone' % name)
        elif cid in pages:
            print('WARNING: %s repeats course %s from %s; left alone' % (name, cid, pages[cid]))
        else:
            pages[cid] = name
    return pages


def q(value):
    return json.dumps(value, ensure_ascii=False)


def page_text(course):
    lines = ['---',
             '# Generated by scripts/sync_catalog.py from the ABS Training portal. Do not edit: the next sync',
             '# replaces it. Change the course on the portal; tags come from TAG_RULES in the script.',
             'generated: true',
             'title: ' + q(course['title'])]
    if course['summary']:
        lines.append('description: ' + q(course['summary']))
    lines.append('course_id: ' + q(course['id']))
    if course['code']:
        lines.append('code: ' + q(course['code']))
    lines.append('tag: ' + q(course['tag']))
    if course['duration']:
        lines.append('duration: ' + q(course['duration']))
    lines.append('format: ' + q(course['format']))
    if course['objectives']:
        lines.append('objectives:')
        lines.extend('  - ' + q(o) for o in course['objectives'])
    if course['audience']:
        lines.append('audience: ' + q(course['audience']))
    if course['prerequisites']:
        lines.append('prerequisites:')
        lines.extend('  - ' + q(p) for p in course['prerequisites'])
    if course['skills']:
        lines.append('skills:')
        lines.extend('  - ' + q(s) for s in course['skills'])
    if course.get('market_sectors'):
        lines.append('market_sectors:')
        lines.extend('  - ' + q(s) for s in course['market_sectors'])
    if course['portal_url']:
        lines.append('portal_url: ' + q(course['portal_url']))
    if course.get('image_file'):
        lines.append('image: ' + q(course['image_file']))
    lines.append('---')
    # Paragraphs inside {% raw %} so portal text can never run as Markdown or Liquid: escaped plain text, or, when the
    # portal description has links, the safe HTML from RichExtractor (escaped text plus checked links only)
    body = course.get('description_html') or [html.escape(p, quote=False) for p in course['description']]
    if body:
        lines.append('{% raw %}')
        lines.extend('<p>' + p + '</p>' for p in body)
        lines.append('{% endraw %}')
    return '\n'.join(lines) + '\n'


def write_if_changed(path, text):
    """Writes LF line endings, as the repository stores them; a Windows checkout's CRLF copy counts as equal."""
    old = open(path, encoding='utf-8', newline='').read() if os.path.exists(path) else None
    if old is not None and old.replace('\r\n', '\n') == text:
        return False
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--check', action='store_true', help='fetch and validate only; write nothing')
    parser.add_argument('--images-only', action='store_true',
                        help='copy images for the courses in _data/catalog.json without fetching course text')
    args = parser.parse_args()

    previous = {}
    if os.path.exists(DATA_FILE):
        try:
            previous = {c['id']: c for c in json.load(open(DATA_FILE, encoding='utf-8'))['courses']}
        except Exception:
            previous = {}

    portal = Portal()
    if args.images_only:
        if not previous:
            print('ERROR: _data/catalog.json is missing or unreadable. Nothing written.')
            return 1
        courses = sorted(previous.values(), key=lambda c: c['title'].lower())
        sync_images(portal, courses, previous)
        write_all(courses)
        return 0

    portal.start()
    results, total = portal.search_results()
    print('Portal lists %d courses (reported total %d)' % (len(results), total))
    shown = shown_test_courses()
    results = [r for r in results if not is_test(r.get('name')) or str(r.get('cid')) in shown]
    for cid in sorted(shown):
        print('Showing test course %s (_data/shown_test_courses.yml)' % cid)

    floor = max(MIN_COURSES, int(len(previous) * MIN_SHARE_OF_PREVIOUS))
    if len(results) < floor:
        print('ERROR: only %d courses returned; expected at least %d. Nothing written.' % (len(results), floor))
        return 1

    courses, failed = [], []
    for r in results:
        try:
            course = fetch_course(portal, r)
            if not course['description'] and previous.get(course['id'], {}).get('description'):
                raise RuntimeError('description missing this time')
            courses.append(course)
        except Exception as e:
            cid = str(r.get('cid'))
            failed.append('%s %s (%s)' % (cid, r.get('name'), e))
            if cid in previous:
                courses.append(previous[cid])
    if len(failed) > len(results) * MAX_FAILED_SHARE:
        print('ERROR: %d of %d courses failed. Nothing written.\n  %s' % (len(failed), len(results), '\n  '.join(failed)))
        return 1
    for f in failed:
        print('WARNING: kept the previous snapshot for ' + f)

    sector_line = apply_market_sectors(portal, courses)
    print(sector_line)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as summary:
            summary.write(sector_line + '\n')

    courses.sort(key=lambda c: c['title'].lower())
    missing = [c for c in courses if not c['description']]
    for c in missing:
        print('NOTE: no description on the portal for %s %s' % (c['id'], c['title']))
    print('Courses: %d, with description %d, objectives %d, audience %d' % (
        len(courses), len(courses) - len(missing), sum(1 for c in courses if c['objectives']),
        sum(1 for c in courses if c['audience'])))
    if args.check:
        for c in courses:
            print('  %-10s %-24s %-28s %-9s %s' % (c['id'], c['tag'], c['format'], c['duration'], c['title']))
        print('Courses with a portal image: %d' % sum(1 for c in courses if c['image']))
        return 0

    sync_images(portal, courses, previous)
    write_all(courses)
    return 0


def apply_market_sectors(portal, courses, cfg=MARKET_SECTOR, catalog_items=None):
    """Adds Market Sector values from a CatalogOut column, maps each course's values to industries (market_sectors,
    shown by the Industry filter; the portal's own values are kept in market_sector_values) and returns the log line.
    Courses without a mapped value keep the starter lists in _data/industries.yml."""
    sources = set()
    if catalog_items is None:
        try:
            catalog_items = json.loads(portal.get(CATALOG_OUT)).get('items') or []
        except Exception as e:
            catalog_items = []
            print('WARNING: CatalogOut not read for Market Sector (%s)' % e)
    by_id, column, score = feed_sectors(catalog_items, cfg)
    if column:
        sources.add('CatalogOut column "%s" (%s)' % (column, MATCH_KIND[score]))
    facet, values, fscore = facet_sectors(getattr(portal, 'facets', []), cfg)
    if facet:
        sources.add('portal search facet "%s" (%s; values: %s)' % (
            facet, MATCH_KIND[fscore], ', '.join('%s (%s)' % v for v in values) or 'none'))
    for c in courses:
        sources.update(c.pop('market_sector_sources', None) or [])
        raw = list(dict.fromkeys((c.get('market_sector_values') or c.get('market_sectors') or []) + by_id.get(c['id'], [])))
        labels, unmapped = map_sectors(raw, cfg)
        c['market_sectors'] = labels
        c['market_sector_unmapped'] = unmapped
        if raw:
            c['market_sector_values'] = raw
        else:
            c.pop('market_sector_values', None)
    line = market_sector_report(courses, cfg, sources)
    for c in courses:
        if c.get('market_sector_values'):
            print('  Market Sector %-10s %-30s -> %-26s %s' % (c['id'], ', '.join(c['market_sector_values'])[:30],
                                                            ', '.join(c['market_sectors']) or '(unmapped)', c['title']))
        c.pop('market_sector_unmapped', None)
    return line


def shown_test_courses():
    """Course IDs listed in _data/shown_test_courses.yml: test courses to show anyway."""
    path = os.path.join(ROOT, '_data', 'shown_test_courses.yml')
    if not os.path.exists(path):
        return set()
    ids = set()
    for line in open(path, encoding='utf-8'):
        m = re.match(r'^\s*-\s*["\']?(\d+)', line)
        if m:
            ids.add(m.group(1))
    return ids


def is_test(title):
    """Portal test records: titles starting zzz (zzz_UAT...) or ending in the word TEST."""
    title = (title or '').strip()
    return bool(re.match(r'zzz', title, re.I) or re.search(r'\bTEST$', title, re.I))


def write_all(courses):
    """Writes one page per course and _data/catalog.json, and deletes pages of courses no longer listed."""
    pages = existing_pages()
    used = set(os.listdir(COURSES_DIR))
    changed = []
    for c in courses:
        name = pages.get(c['id'])
        if not name:
            base = slugify(c['title'])
            name, n = base + '.md', 2
            while name in used:
                name, n = '%s-%d.md' % (base, n), n + 1
            used.add(name)
        if write_if_changed(os.path.join(COURSES_DIR, name), page_text(c)):
            changed.append(name)
    # Courses no longer on the portal lose their page (the safety checks above have already passed)
    keep = {c['id'] for c in courses}
    for cid, name in pages.items():
        if cid not in keep:
            os.remove(os.path.join(COURSES_DIR, name))
            changed.append(name + ' (removed)')

    data = {'source': CATALOG_URL, 'count': len(courses), 'courses': courses}
    old = json.load(open(DATA_FILE, encoding='utf-8')) if os.path.exists(DATA_FILE) else {}
    old_body = {k: v for k, v in old.items() if k != 'updated'}
    data['updated'] = old.get('updated') if old_body == data else time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    if write_if_changed(DATA_FILE, json.dumps(data, ensure_ascii=False, indent=1) + '\n'):
        changed.append('_data/catalog.json')
    print('Changed: %s' % (', '.join(changed) if changed else 'nothing'))


if __name__ == '__main__':
    sys.exit(main())
