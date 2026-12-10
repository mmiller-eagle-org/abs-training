# ABS Training website: project notes

Handoff notes for abs-training.com: how the site works, what has been done, and what is still open.
Last updated November 6, 2026 (Thank You page).

## At a glance

| | |
|---|---|
| Live site | https://abs-training.com |
| Repository | `mmiller-eagle-org/abs-training` (public) |
| Hosting | GitHub Pages, legacy build from the `main` branch. Merging to `main` publishes the site. |
| Generator | Jekyll (built by GitHub Pages). Tailwind CSS from its CDN, Montserrat and Maitree from Google Fonts, Material Symbols icons. |
| LMS | Seertech at https://portal.abs-training.com (site `abs`, region `gl`, language `en-us`) |
| Analytics | Google Tag Manager `GTM-5W4KPWDJ` loading Google Analytics 4 `G-0LT6YRRFZH`, with a custom cookie banner (Consent Mode v2) |
| Contact | Contact Us page `/contact/` (Microsoft Dynamics 365 form); email abstraining@eagle.org shown there and on the Cookie Policy |

This file is excluded from the website build in `_config.yml`, so it is not published as a page. It is visible to anyone who views the repository.

## How changes are made

1. Work on a branch and open a pull request into `main`.
2. The **Pages build check** workflow (`.github/workflows/pages-build-check.yml`) runs the same Jekyll build GitHub Pages uses. It checks that key files exist (home page, cookie policy, course catalog and course view pages, sitemap, robots.txt, CNAME and the scripts in `assets/js/`), that the catalog's course list JSON is valid and has every course page, and that the course view page is `noindex` and not in the sitemap. It uploads the built site as an artifact named `site-preview`. It does not deploy. It also runs on demand: `gh workflow run pages-build-check.yml --ref <branch>`.
3. To preview a pull request locally, download the artifact and serve it:
   ```powershell
   gh run download <run-id> -n site-preview -D <folder>
   python -m http.server 8080 --bind 127.0.0.1 --directory <folder>
   ```
   The portal feeds only allow the `https://abs-training.com` origin, so course lists and class dates do not load from `127.0.0.1`. To test them, use Playwright and route `https://abs-training.com/**` to the downloaded folder (see Testing reference).
4. Merge the pull request. GitHub Pages republishes within a few minutes. Check progress with `gh api repos/mmiller-eagle-org/abs-training/pages/builds/latest`.

Notes:
- Ruby and Jekyll are not installed locally. Rely on the build check workflow, not a local Jekyll build.
- Many files use Windows line endings (CRLF). Keep them as they are and save files as UTF-8 without a byte-order mark.
- Accessibility target is WCAG 2.2 AA. UI changes have been reviewed with the accessibility-agents specialists (contrast, ARIA, live regions, screen reader) and axe-core. Reports are kept locally in `.a11y-history/` (not committed).
- Brand rules come from the ABS brand guidelines: ABS Blue `#002A4E`, ABS Red `#DA1F33`, secondary colors in `_includes/head.html`, AP style for copy, and title case on buttons.
- Color direction (chosen November 19, 2026, option A of three mockups): ABS navy and red stay the base, and the artwork's colors appear only as small accents. Section heading bars use `.accent-bar` and the strips under the home hero and above the footer use `.accent-strip` (both are the graphics team's colorful pattern); Featured Courses cards have an ABS yellow (`#FFAD0A`) top edge. The brand guide doesn't define gradients or patterns, so Marketing and Communications should confirm this use.
- ABS training graphics (`assets/images/training/`) are shown as delivered, never recolored or cropped through their shapes. Each Training by Industry tile is one card: the artwork (transparent background) is the top and a white card body continues from it, sliding up behind the artwork to `card_top` in `_data/industries.yml` so there's no seam. The Setting The Standard block works the same way sideways from 1024px (it was 1280px until December 3, 2026): the artwork is the card's left side and the white card body with the heading and buttons continues from it. On tablets and phones the whole block is one white card with the artwork at its top, so the white space beside the artwork's slanted frame is inside the card. Text never goes directly on the header banner or the colorful pattern: the home hero text sits on a frosted-glass navy panel (`.glass-panel` in `_includes/head.html`: 70% navy plus blur, solid navy where the browser can't blur or the visitor asks for less transparency; keep it at 65% or more) and, on phones, below the banner and the newsletter text on a solid navy card. White text on the blue pattern needs the navy wash in `_includes/page-header-bg.html`.
## Site structure

| Path | What it is |
|---|---|
| `_config.yml` | Site settings, portal URLs, GTM and GA4 IDs, the `courses` collection |
| `index.html` | Home page: hero (header banner, text on a navy panel; Browse Courses, Contact Us), Setting The Standard For Training, Training by Industry (Marine, Offshore and Government tiles, each linking to the catalog filtered by that industry), Featured Courses (live next date), How Can We Help, newsletter |
| `courses/index.html` | **Course Catalog** at `/courses/`: search and browse every course (see Course catalog below) |
| `courses/view.html` | **Course view** at `/courses/view/?id=<course ID>`: a fallback for a course added on the portal since the last daily sync. `noindex`, not in the sitemap. |
| `_courses/*.md` | One file per course page, 56 in all, **every one generated from the portal** by the daily sync (`generated: true`). Do not edit them; the next sync overwrites them. Front matter: `title`, `description` (one-sentence summary), `course_id` (Seertech ID), `code`, `tag`, `duration`, `format`, `objectives`, `audience`, optional `prerequisites`, `skills`, `portal_url` |
| `_data/featured.yml` | The home page's Featured Courses: course IDs in display order (up to six shown) |
| `_data/industries.yml` | Training by Industry: the home page tiles (label, photo) and which courses each industry's catalog filter shows |
| `_data/market_sector.yml` | Which Seertech attribute holds a course's Market Sector: the content object attribute **MarketSector (225723077)**; the user attribute Market_Sector (225569412) is ignored. Read by the sync and, through `window.absMarketSector` in `_includes/head.html`, by `assets/js/course-catalog.js` |
| `_includes/course-industries.html` | Works out a course's industries from its portal Market Sector tags or the starter lists in `_data/industries.yml` |
| `_data/catalog.json` | Portal snapshot of every course (description, objectives, audience, code, format, duration, tag, categories, skills, price, image), written by the daily sync. The course layout falls back to it for the course code. |
| `scripts/sync_catalog.py`, `.github/workflows/sync-catalog.yml` | The daily portal sync (see Course pages from the portal below). `scripts/` is excluded from the site build. |
| `_layouts/default.html` | Page shell. Consent Mode defaults and the saved choice are applied here before GTM loads. A page with `noindex: true` in its front matter gets a robots `noindex` tag. |
| `_layouts/course.html` | Course page, including the course photo and the live **Upcoming Classes** panel |
| `_includes/upcoming-classes.html`, `assets/js/upcoming-classes.js` | The Upcoming Classes panel, shared by course pages and the course view page |
| `_includes/site-courses-json.html` | Writes the `_courses/` pages into the catalog and view pages as JSON, so they merge with the portal list |
| `_includes/head.html` | Meta tags, Tailwind config with brand colors, shared `.btn`, `.tag` and `.eyebrow` styles |
| `_includes/help-cards.html` | The "How Can We Help?" cards, shared by the home page (three across) and the Contact Us sidebar (stacked, Course Catalog and Course Calendar only; the "Prefer Email?" card was removed in December 2026. The email address still shows on /contact/ if the form fails to load) |
| `_includes/nav.html`, `footer.html` | Header: Industries, Courses, Why ABS, **Contact Us** (`/contact/`; was "Support" linking to the home page section until November 6, 2026), Course Catalog, Log In. Menu button below 1024px; Log In moves into the menu below 640px. The logo sits at the left edge of the page container and the links, Course Catalog and Log In at its right edge. **Layout rule:** every page (header, footer, home sections, page headers and content) uses the same `container mx-auto px-6 lg:px-8` box with no narrower centered column inside it, so the logo lines up with the content on every page and screen width; long text keeps a readable width with `max-w-3xl` (left-aligned, not centered). **Desktop edges (1024px and up):** two reference lines, the left edge of the logo's *visible* artwork and the right edge of the Log In button's outline, equal the container's content edges, and every block starts on the left line; cards, grids, sidebars, the newsletter band, the Training by Industry cards and the footer end on the right line (left-aligned text and the hero's glass panel may end short). Artwork with built-in empty space is aligned by what you see: the logo link is pulled left 5.75px (the PNG's transparent padding, 45/1950 of its width each side; change it if the logo height changes), the Setting The Standard artwork is pulled left 3.1% of the card (its 6.2% white space), and each industry card is exactly the visible artwork (74.3% of its column; the first hugs the left edge and the last the right edge on desktop). `scrollbar-gutter: stable` keeps pages from shifting when a scrollbar appears. `tests/edge_alignment.py` checks all of this on every pull request. Course links get `aria-current` in `/courses/`, Contact Us on `/contact/` ("page") and the Thank You page ("location"). And footer |
| `_includes/universal-nav.html` | **ABS family bar** ("ABS family of sites" navigation, modeled on the bar at the top of abswavesight.com): ABS (eagle.org) \| a capsule "ABS Group › ABS Training" \| ABS Wavesight (abswavesight.com). ABS and ABS Wavesight are separate companies; ABS Training is part of ABS Group, so the two share one capsule. ABS Training is this site: bold, ABS red underline, `aria-current="true"`. The other links open in a new tab (as on Wavesight's bar) with "(opens in a new tab)" for screen readers. From 640px up it is a slim 36px strip (#001630, ABS navy darkened 25%) above the header, in `_layouts/default.html` after the skip link, right-aligned to the Log In button's right edge; it scrolls away with the page (the header isn't sticky). Below 640px, where the names can't fit on one line at a readable 12px, it sits at the top of the phone menu instead (`include.menu`, in `_includes/nav.html`) as a short stacked list with the same capsule. Contrast: white text 15.3:1 on the capsule, red underline 3.08:1 (the current site is also marked by bold text and `aria-current`). The header search scrim also makes the bar inert while open. `tests/edge_alignment.py` checks its right edge. Names and URLs come from Wavesight's own bar (checked December 3, 2026); ABS QE is left out at the owner's request |
| `assets/abs-training-logo-white.png` (+ `-480`, `-720` PNG and WebP) | ABS & Affiliated Companies **Training** wordmark (white on transparent, 1950 x 376), in the header and footer since December 2026. 36px tall on phones, 40px on tablets, 48px on desktop and in the footer. Below 640px Log In moves into the phone menu so the wide wordmark fits. The footer logo links to the training home page |
| `_includes/consent-banner.html`, `assets/js/consent.js` | Cookie banner and the Cookie Settings button |
| `cookie-policy.html` | Cookie Policy page at `/cookie-policy/` |
| `privacy.html`, `_includes/privacy-policy-content.html` | Privacy Policy page at `/privacy/` (footer and Cookie Policy link here). The text is in the include, so a new version can replace it without touching the page; update `last_updated` and `last_updated_iso` in `privacy.html` at the same time |
| `contact.html`, `assets/js/contact-form.js` | **Contact Us** page at `/contact/` with the Dynamics 365 form (see Contact Us form below) |
| `newsroom.html`, `assets/images/newsroom/`, `scripts/newsroom_hero.py` | **Newsroom** at `/newsroom/`: hero banner (graphics team image) and the Elfsight Blog widget (see Newsroom below). In the header bar from 1280px, the phone menu and the footer |
| `contact-thank-you.html`, `assets/js/thank-you.js` | **Thank You** page at `/contact/thank-you/`, shown after a successful submission. `noindex`, not in the sitemap. |
| `assets/js/course-offerings.js` | Loads class dates from the Seertech feed and formats them |
| `assets/js/course-catalog.js` | Loads the all-courses feed, merges the course pages and matches search words |
| `assets/js/catalog-page.js`, `assets/js/course-view.js` | Page logic for `/courses/` and `/courses/view/` |
| `assets/js/header-search.js`, `_includes/header-search-form.html`, `search-data.json` | Header search (see Course catalog) |
| `assets/js/analytics.js` | Sends site events to the GTM data layer |
| `assets/images/training/` | ABS training graphics from the graphics team (November 2026), each as WebP plus a JPEG fallback at two or three widths: `marine`, `offshore`, `government` and `cyber` (industry artwork, PNG fallback; their white background was converted to transparency, the artwork is otherwise unchanged; Cyber is saved for a future tile), `setting-standard`, `header-banner`, and the tile patterns `bg-grey`, `bg-blue` and `bg-colorful`. Originals aren't stored here; ask graphics for them |
| `_includes/training-picture.html` | Responsive `<picture>` for those graphics (WebP with JPEG fallback, width/height set, lazy unless `priority`) |
| `_includes/page-header-bg.html` | Blue tile pattern plus navy wash behind page headers (Course Catalog, Contact Us, Thank You, Cookie Policy, no-photo course pages, `/courses/view/`) |
| `assets/images/courses/` | Course photos copied from the portal by the sync: `<course id>.jpg` (800?400) and `<course id>-400.jpg` (400?200). Don't edit by hand |
| `assets/images/course-default.jpg` (+ `-400`) | Default course photo for catalog and Featured cards of courses without a portal photo |
| `sitemap.xml`, `robots.txt` | Generated by `jekyll-sitemap`; robots.txt points to the sitemap |

### Courses

Course pages live at `/courses/<file-name>/`. All 56 are created, updated and deleted by the daily sync (below). A page keeps its file name, and so its URL, for as long as the course stays on the portal; new courses get a file name made from their title.

**Featured Courses on the home page** come from `_data/featured.yml`: a list of course IDs in display order. To change them, edit that file (find a course's ID in its page's `course_id`, or in the portal URL as `in_rcoId`). The home page shows the first six whose course still exists, and skips any ID whose course has left the portal.

| Featured order | Course | Seertech ID |
|---|---|---|
| 1 | Maritime Incident Investigation and Root Cause Analysis | 226074832 |
| 2 | ISM Code Internal Auditor | 224266683 |
| 3 | DPA Requirements: Effective SMS Implementation | 226074836 |
| 4 | FPSO Classification Requirements and Risk-Based Inspection (RBI) | 226074844 |
| 5 | Advanced Maritime Incident Investigation and Root Cause Analysis | 226070634 |
| 6 | Train the Trainer (USCG Accepted) | 226074865 |
| not featured | Tanker Management and Self-Assessment (TMSA 3) Essentials | 226074851 |
| not featured | Orientation to In-Service Classification and Statutory Surveys | 226074850 |
| not featured | Gas Carrier Systems and Cargo Handling Equipment Introduction | 226074858 |

New portal courses get a page automatically the next day, and a course removed from the portal loses its page. There are no hand-written course pages any more: course text, objectives, audience and format are changed on the portal, and topic tags in `TAG_RULES` in `scripts/sync_catalog.py`. The nine pages that used to be hand-written (the six featured courses, TMSA 3 Essentials, In-Service Classification orientation and Gas Carrier Systems) were switched to the sync on November 4, 2026, keeping their URLs; their summaries changed from short hand-written lines to the portal description's opening sentence.

### Course pages from the portal (daily sync)

- The portal's course detail pages hold each course's description, objectives and audience, but they do not allow other sites to read them in the browser. So the **Sync course catalog** workflow (`.github/workflows/sync-catalog.yml`) runs `scripts/sync_catalog.py` every day at 10:17 UTC and on demand (Actions > Sync course catalog > Run workflow).
- **It commits straight to `main`** (as github-actions[bot]) when something changed, after a successful Jekyll build, and then asks GitHub Pages to rebuild. That is how new or edited portal courses appear on the site without a pull request. Data-only commits titled "Sync course catalog from the ABS Training portal" are expected in the history. On pull requests that change the sync, it only checks the portal and writes nothing.
- What it does: opens an anonymous portal session (no login), reads the portal's own catalog search (all 56 courses), then for each course reads the course details page (Description, Objectives, Audience, any Prerequisites), the course code (SKU, for example C-AST019) and categories/skills widgets, and the public offerings feed for formats. Online courses fall back to their offering page. HTML is converted to plain text and escaped; page bodies sit inside `{% raw %}` so portal text cannot run as Markdown or Liquid.
- Mapping into the page fields:
  - `description` (the summary on cards and the page hero): the description's first sentence, kept whole (never cut off). A short opener is joined with the next sentence; an opener over 200 characters is replaced by a following "Participants…" / "In this course…" sentence when there is one.
  - `duration`: "Three-Day" becomes "3 days", "one-Hour" becomes "1 hour".
  - `format`: Virtual Class, Classroom, Classroom and Virtual Class (the course has both kinds), Learning Path or, once Seertech uses it, eLearning. The labels come from `_data/formats.yml` (see Course formats below). A virtual-class course on the portal that currently has only classroom dates (with a Register Interest entry for virtual) counts as both.
  - **Learning paths** (series of courses enrolled in together) have their own portal page (`clmsLearningPathDetails`). The sync reads the description from it, leaves `duration` empty (the page lists each module's length, not the path's) and sets `portal_url` to that page, which the course page's **View the Learning Path** button opens.
  - `tag`: chosen by `TAG_RULES` at the top of `scripts/sync_catalog.py` (title words first, then the portal's skills, then its categories), using the site's words (Auditing, Safety, Maritime, Offshore, Tankers, Gas Carriers, Classification, Instructor Training) plus Marine Fuels, Engineering, Hull and Structures, Hazardous Areas, Materials and Welding, Maritime Security, Maritime Labour and Leadership. Edit that list to relabel courses.
- **Safety checks:** nothing is written if the portal returns fewer than 20 courses or under 80% of the previous count, or if more than 20% of course pages fail. A course whose page fails keeps its previous snapshot. Pages for courses removed from the portal are deleted, but only after those checks pass. Output uses LF line endings, as the repository stores them.
- **Course photos:** each course's portal image (from its course details page) is copied into `assets/images/courses/`, so the site doesn't load images from the portal.
  - Each photo is cropped to 2:1 and saved at 800?400 and 400?200 as compressed JPEG (about 3.5 MB for 54 courses). The pages pick the size with `srcset`.
  - A photo is downloaded again only when its portal URL changes (the portal adds a version number when an image is replaced). Photos of removed courses are deleted. `image_file` in `_data/catalog.json` and `image` in each course page's front matter point to the copy.
  - Portal images that are logos or banners (width:height outside 1.4?2.8, or under 400px wide) are skipped and marked `image_skipped`. Today that's 226417341 Final Examination (NDE), whose image is the ABS Training logo. 226137654 Hazardous Areas Self-Paced Training Bundle has no portal image. Both show the default photo.
  - Five Hazardous Areas courses share one portal image (hazard symbols); change it on the portal if you want them to differ.
  - Photos need Pillow (installed by the workflow). If Pillow is missing or a download fails, the course keeps its previous photo and the text sync still runs.
  - **Course page header:** the course's own photo is the background, under an ABS navy gradient. On desktop the photo fills the right side and the text sits on the solid navy left side (text column limited to `max-w-xl`); on phones the photo sits behind the text under 80%+ navy. White text always has at least 80% navy behind it (the breadcrumb is white at 80% opacity, so it needs that much); don't lighten the gradient or widen the text column without re-checking contrast. Courses without a photo, and the `/courses/view/` fallback, get the blue tile pattern header instead.
  - Also shown at the top of each Course Catalog card and the home page Featured Courses cards (the default photo for courses without their own).
  - They're illustrative stock photos next to the course title, so they have empty alt text (`alt=""`); the title already names the course.
- Run it locally: `python scripts/sync_catalog.py --check` (fetch and report only), `python scripts/sync_catalog.py` (update `_data/catalog.json`, `_courses/` and the photos) or `python scripts/sync_catalog.py --images-only` (copy photos for the courses already in `_data/catalog.json`, without fetching course text). Python 3 standard library, plus Pillow for photos.
- Three portal courses have no description on the portal: 223753426 ABS: Ammonia as Marine Fuel Introduction, 224892634 ASC003 Maritime Incident Investigation and 226417341 Final Examination (NDE). Their pages show "A full description of this course is not available yet" with the training email.

### Course catalog (`/courses/`)

- Loads every course live from the public all-courses feed: `https://portal.abs-training.com/ws/report/out/abs/CatalogOut?offset=1&limit=100&p_region=gl`. It allows the `https://abs-training.com` origin by CORS and needs no login. It returns 55 courses (`hasMore` false). It times out after 10 seconds.
- Feed quirks:
  - Fields used: `courseId`, `courseTitle`, `contentType`, `offeringType`, `courseIdentifier`, `courseDetailsURL`, `shortDescription`. `offeringType` `S` is self-paced online and `H` is a channel (an online bundle). `contentType` is "Virtual Class", "Online", "Classroom" or "Channel".
  - `offeringCount` is unreliable (0 for courses that have classes), and `offeringDates`, `location` are always empty. Not used.
  - `price` is set only for online items; prices are not shown (same rule as class dates).
  - `shortDescription` is set for 3 courses, one of them a placeholder ("This course is about..."); placeholders and anything under 40 characters are hidden.
  - `courseDetailsURL` is set only for online items. For other courses the portal details link comes from the course's first offering in the offerings feed; a portal details URL built from the course ID alone opens an error page.
  - **Keyword search:** add `&keyword=<word>`. It matches whole words in titles and the portal descriptions ("auditor" works, "aud" does not), returns courses containing any of several words, treats `%` as a wildcard, and returns everything when the text has an unmatched quote. `p_keyword` and `p_search` are ignored.
- How the page searches: each word is matched instantly against what the site has: title, summary, topic tag, format, course code, and each course page's full text (description, objectives, audience, skills and portal categories, written into the page by `_includes/site-courses-json.html`). Words of 3+ letters are also sent to the feed one at a time, so a course matches when **every** word is found either on the site or in its portal description. Results are ordered: all words in the title, then other site matches, then portal-description matches (labeled "Found in the full course description"), each A to Z.
- **Merge with course pages:** courses in `_courses/` replace the feed record with the same ID (their title, description, topic tag, duration, format and page link win). Course pages missing from the feed are still listed and searchable. 226074832 (Maritime Incident Investigation and Root Cause Analysis) is on the portal's own catalog but not in CatalogOut, so it appears only through its course page.
- **All 56 courses are listed**, matching the portal catalog: the 55 feed records plus 226074832 from its course page. This includes 226417341 "Final Examination: Welding, Metallurgy, Inspections and Nondestructive Evaluation (NDE)" and 224892634 "ASC003 Maritime Incident Investigation" (Classroom), which were kept at the owner's request on November 4, 2026. Portal test records are skipped: titles starting `zzz` (zzz_UAT…) or ending in the word `TEST`, unless their course ID is listed in **`_data/shown_test_courses.yml`** (one line per course; delete the line to hide it again at the next sync). The file is empty now: 230555562 "Process Safety Management TEST" was shown there on December 3, 2026 so Seertech could check description links, and hidden again the same day; its commented line is kept as an example. (`isListed` in `assets/js/course-catalog.js` and `is_test` in `scripts/sync_catalog.py`, which keep the same rule; the sync removes the page of a course it skips).
- **Industry filter:** All, Marine, Offshore, Government (from `_data/industries.yml`), with counts. The home page's Training by Industry tiles open `/courses/?industry=<id>#results-title`. Which courses an industry shows, checked per course:
  1. **The portal's Market Sector**, once Seertech publishes it. It is the content object attribute **MarketSector** (id 225723077, label "Market Sector") that Jennifer Harrison's team sets on each course profile; the user attribute Market_Sector (225569412) has the same label and is never read (`_data/market_sector.yml`). The sync looks for it in every public place it could appear: a **CatalogOut report column**, a **portal search facet or result field**, the **course details page's content attributes** (where the SKU is shown today) and a "Market Sector" group in the **course categories**. A column, facet, class or field carrying the attribute's id or name wins over a generic "sector"/"industry" name. Values may be one string ("Marine, Offshore", or separated by ; or |) or a list. Each value is matched to an industry's `portal_names` (ignoring case, spaces and "&" vs "and", so "Oil & Gas" = Offshore, "Maritime" = Marine, "Naval" = Government); a course with several sectors is in each; values that match no industry are listed in the sync log, never guessed. The sync writes the industries to `market_sectors` on the course page (and the portal's own values to `market_sector_values` in `_data/catalog.json`); a tagged course follows them and the starter lists are ignored for it. The catalog applies the same rules to a CatalogOut column for courses the sync hasn't copied yet (`sectorKey` and `feedIndustries` in `assets/js/course-catalog.js`).
     - Every sync logs (and adds to the Actions run summary) one line: `Market Sector: detected in <source> <field> (attribute id/name match); N of M courses tagged; unmapped values: ...` or `Market Sector: not found in any public source ...`.
  2. **Until then, the starter lists** in `_data/industries.yml`: Marine is every course except four offshore-unit courses (so new portal courses land there), Offshore lists 16 courses (offshore units, hazardous areas, risk, gas liquids, welding and NDE) and Government lists 9 (naval and government shipbuilding, repair and sustainment, plus Train the Trainer (USCG Accepted)). A course can be in several. These were a first pass written on November 18, 2026 for the owner to review. Edit the file; the site updates on the next build.
  - As of December 3, 2026 Market Sector isn't public anywhere: not in CatalogOut (its 15 columns are unchanged), the offerings feed, the portal search (its filters are Category, List of Skills, Delivery Method, Location and dates; no category or skill names Marine, Offshore or Government), any course or learning path details page, or their 9 widget types (the content attributes widget shows only the SKU). Neither 225723077, 225569412 nor "sector" appears in any of them. Seertech confirms it's set on their side. No other public `/ws/report/out/abs/` report was found.
  - A course in the live feed that the sync hasn't copied yet has no industry, so it shows only under All.
- Format filter: Virtual Class, Classroom, Learning Path (and eLearning once a course has it), with counts for the current search. Course pages use their front-matter `format` ("Classroom and Virtual Class" counts as both). Old links keep working: `?format=bundle` opens Learning Path, and `?format=online` opens eLearning, or all formats while no course has it.
- **Header search** (every page): a search box in the menu bar suggests courses as you type. **Desktop:** the magnifier button beside Course Catalog turns into the red **Search** button (magnifier plus "Search") and a white field grows leftward out of it over Industries, Courses, Why ABS and Contact Us (which fade out and become inert). Field, **Close search** (X) and the red Search button are one rounded shape whose right end is exactly where the magnifier was; the magnifier button is hidden and inert while open, so there is only one Search control. The field is revealed with `clip-path` (no layout shift), with a smooth 0.32s ease-out, then the whole shape settles softly (it reaches about 0.6% further left and eases back over 0.36s; `hs-stretch` in `_includes/head.html`; toned down from a 2% bounce on December 3, 2026); nothing white ever shows outside its own outline, and the stretch never reaches the logo (the field starts 48px after the logo, or at the first link at 1024px). Suggestions appear only after the field has finished growing. The logo, Course Catalog and Log In never move. The page below blurs and dims under a scrim (`.hs-scrim`; solid navy at 82% without blur support or with reduced transparency), stops scrolling and becomes inert, so Tab goes logo, field, Close search, Search, Course Catalog, Log In. Escape (from anywhere), Close or a click on the scrim closes it and returns focus to the magnifier. Reduced motion: instant. The logo is 40px tall at 1024–1279px to make room. **Phones and tablets:** "Search courses" label, then a full-width 48px white field ("Search courses" placeholder, 16px text) with Clear (X, once there is text) and the red Search button attached at its end (magnifier only below 360px; still named Search); the suggestions span the full menu width and flow in the menu (the page scrolls; no scroll area of their own). No scrim on phones: the menu sits in the page flow. Logo heights are in px so a larger text size never pushes the menu button off small screens.
  - Data: `assets/data/search.json` (built from `search-data.json`: every course page via `_includes/site-courses-list.html`, the same list the catalog uses, plus `_data/featured.yml` and the industries) merged with the live CatalogOut feed by `assets/js/course-catalog.js` (shared with the catalog), so new portal courses show up and removed ones disappear without a code change, and test records (titles starting zzz or ending in TEST) never appear. Nothing loads until the box is first used; the feed is cached in sessionStorage for 15 minutes; if the feed fails, suggestions come from the course pages alone. No cookies.
  - Ranking (`score()` in `assets/js/header-search.js`): the title starts with the search > a whole word in the title > the start of a title word > the course code > the category tag or industry (Marine, Offshore, Government) > the description and page text. Every word must match somewhere; matching ignores case and accents and folds simple plurals ("audits" finds "auditor"). Up to 6 suggestions (title plus category, format and length) and "See all N results for …". Before typing, a tap or click shows up to 4 Popular courses from `_data/featured.yml`.
  - Keys: Down/Up move (and open), Home/End jump while a suggestion is highlighted, Enter opens the highlighted course or runs the catalog search (`/courses/?q=`), Escape closes the list, then clears the box, then closes the search (desktop) or menu (phones). ARIA 1.2 combobox with a listbox; a polite status message announces the number of suggestions.
- Links: `/courses/?q=fuel&industry=offshore&format=virtual` opens a search (each part optional), and `/courses/#course-search` focuses the search box. The home page hero has no search box (removed November 4, 2026 at the owner's request); its **Browse Courses** button and the Setting The Standard **Search Courses** button open the catalog.
- If the feed fails, the page lists the course pages on this site with a notice and a link to the portal catalog. With no JavaScript, it lists the course pages and the portal link.
- Every course has its own page now. A course that appears in the live feed before the daily sync has copied it links to `/courses/view/?id=<course ID>`, which shows the title, format, the live Upcoming Classes panel and a **Full Course Details** link to the portal. Course IDs that have a page redirect to it. Unknown IDs show "Course Not Found".
- Learning paths have no class dates of their own. Their Upcoming Classes panel becomes **Learning Path** with a **View the Learning Path** button to the portal (same tab, like Register and Enroll Now).
- eLearning (self-paced) courses have no class dates. Their panel becomes **Start Anytime** with an **Enroll Now** button to the portal. No course uses it today (see Course formats).

### Course formats (`_data/formats.yml`)

- One settings file names the formats for the whole site: the catalog Format filter (in order), course pages, catalog and Featured cards, header search suggestions and the sync. Each format has an `id` (used in links such as `/courses/?format=path`; don't change it), a `label`, an icon and `show` (`always`, or `when-used` = the filter option appears only while some course has the format). `aliases` map old link values.
- How Seertech marks them, and what the site shows:
  - Virtual Class: search pictogram `virtual`, CatalogOut `contentType` "Virtual Class", class `offeringType` W.
  - Classroom: pictogram `classroom`, `contentType` "Classroom", class `offeringType` C. A course with both kinds shows "Classroom and Virtual Class" and is listed under both filters.
  - Learning Path: pictogram `learning-path`, `contentType` "Learning Pathway", `offeringType` LP (older "Channel" bundles, `offeringType` H, count too).
  - eLearning: pictogram `self-paced`, `contentType` "Online", `offeringType` S. **Dormant:** Seertech removed Self-Paced Online on December 3, 2026 and expects to bring it back as eLearning. When courses are tagged again, the sync labels them eLearning, their pages get the Enroll Now panel and the filter option appears by itself. If Seertech picks another name, change `label` in the file.
- On December 3, 2026: 45 Virtual Class, 2 Classroom and Virtual Class (224266683 Maritime Risk Assessment, 226074833), 1 Classroom (224892634 ASC003), 2 Learning Paths (230011083 Cybersecurity for Auditors Web-Based Program, 230353818 Cybersecurity for Auditors Web-Based + Workshop Program), no eLearning. All three main options are always shown (the owner asked for exactly those three).
- **Why the December 3 refresh missed it:** the sync ran and read the portal correctly, but it only knew the pictograms virtual, classroom, self-paced and channel. Seertech's new `learning-path` value fell through to the default, Virtual Class, and the path's page layout (nine module cards) made it take the first module's "35 minutes" as the duration and miss the description. Fixed: the sync and the catalog script read the format names from `_data/formats.yml` and recognise learning paths.

### Newsroom (`/newsroom/`)

- **The posts live in Elfsight, not in this repository.** They are the Elfsight **Blog** widget "ABS Training Newsroom" (widget ID `65f8a0df-f9f4-4ed6-84d1-148eb31ad8b4`). Write, edit, order and publish posts in the Elfsight dashboard (dash.elfsight.com, ABS account); a published change shows on the site at once, with no pull request or site build. Opening a post shows it on the same page (`/newsroom/?blogPost=<post>`). The embed code (script plus div) is pasted in `newsroom.html` exactly as Elfsight supplies it, and the script loads only on this page.
- **Page:** page header with the hero banner, breadcrumb, eyebrow, h1 "Newsroom" and the intro line "Stay updated with the latest news and insights from ABS Training." (also the page description; in `newsroom.html`), then a "Latest News" section with the widget. Space is reserved for the widget so the page doesn't jump; "Loading the latest news" shows until it draws, and after 20 seconds without it a short error note appears (announced to screen readers). The site gives the widget's links the navy focus ring, which Elfsight doesn't provide.
- **Hero banner:** `assets/images/newsroom/hero-{768,1280,1920,2560}.jpg` and `.webp`, made from one master by `python scripts/newsroom_hero.py <master>` (Pillow). Master **3840 x 1440 px (8:3)**, sRGB, no text in the image. Phones and tablets (below 1024px) show it as a full-color 2:1 strip above the text, cropped from the left; from 1024px it fills the header (400px tall at 1024-1279px, 440px at 1280-1535px, 480px from 1536px) under a navy wash on the left 50-62% where the text sits, cropped from the top, bottom and left, never the right (`object-position: 100% 50%`). Keep faces, logos and the subject in x 2400-3740 and y 360-1080 of the master (the right 37%, middle half of the height); only that area shows on every screen and stays clear of the wash. The placeholder is the home page's header banner artwork.
- **Header bar:** at 1024-1279px the bar has no room for a fifth link (Log In would pass the right edge), so Newsroom shows in the bar from 1280px and is in the footer at 1024-1279px (and in the menu below 1024px).
- **Third parties:** the widget loads from elfsightcdn.com, universe-static.elfsightcdn.com, core.service.elfsight.com, files.elfsightcdn.com and elfsight.com (post images), plus Roboto from Google Fonts. Elfsight's servers set three cookies on their own domains: `elfsight_viewed_recently` (15 seconds, view counting), Cloudflare's `_cfuvid` (session) and `__cf_bm` (30 minutes, bot protection). No local or session storage, no Google Analytics, and it doesn't read the site's consent choice. Not yet listed in the Cookie Policy (see Outstanding items).
- **Analytics:** the widget is ordinary page content (no iframe or shadow DOM), so `assets/js/analytics.js` sees its clicks: post links stay on this site (no event), and an external link inside a post sends `outbound_click` with link_location "news-title" (checked with a link to eagle.org in a post).

### Contact Us form (`/contact/`)

- The page embeds ABS's Microsoft Dynamics 365 Customer Insights - Journeys form exactly as supplied (form ID `86a9a3fa-0bda-f111-a05d-7c1e52474379`, org `6a66b64d-3e30-42dc-bbc2-cefdc7f9fc29`, US region). The FormLoader script loads only on this page. Submissions go straight from the visitor's browser to Dynamics and create a lead; nothing passes through this site.
- Visible fields: First Name, Last Name, Email, Business Phone, Company Name, Job Title, Country (a lookup that suggests values as you type), Comments / Questions (required since November 6, 2026), a required acknowledgment box, and an optional marketing opt-in. Hidden fields set by Dynamics: Lead Name "ABSB-RT ABS-Training Contact Us Form", Lead Type, Lead Source "Website", Topic Names "Training Solutions", Campaign "Marketing-Undefined", and ABSG Page URL, which the form fills with the page address (including `?course=`). There is no CAPTCHA on this form.
- `assets/js/contact-form.js` (loaded before the FormLoader):
  - **Cookies:** the form sets no cookies or storage when it loads. After a successful submission Dynamics would set `msdynmkt_formsubmissionid` (1 year), which links the browser to the CRM record. The script's `window.disableCookiesUsage` (Dynamics' documented switch) blocks it unless the visitor saved **Advertising** consent in the cookie banner. Listed in the Cookie Policy.
  - When the form appears, Dynamics records a "form visit" with the page address only (no cookies or identifiers).
  - **From a course page:** course pages link to `/contact/?course=<course title>`. The page shows the course above the form and adds "I would like to know more about: <course>" to Comments if empty. The course name also goes into `generate_lead`.
  - **Accessibility fixes after the form loads:** removes placeholders and mismatched titles, adds `autocomplete` to name, email, phone, company and job title, and marks the Privacy Policy link as opening a new tab. It also replaces the browser's validation bubbles with written errors under each field (`aria-invalid` + `aria-describedby`, focus on the first, count announced). After sending, it announces Dynamics' result message and moves focus to it. Brand and contrast fixes are in a `<style>` block in `contact.html`: field and checkbox-box borders #6B7280, focus outline, error colors, and layout (the form's own side padding is removed so every field and both checkbox boxes share one width and left edge at all screen sizes, with 28px between the comments, the two boxes and Submit).
  - If the form hasn't loaded after 15 seconds, the page shows the email address instead.
  - **After sending:** the redirect to the Thank You page is **set in the Dynamics form editor** (published November 6, 2026; the form's `data-redirecturl` is `https://abs-training.com/contact/thank-you/`) (form redirect URL `https://abs-training.com/contact/thank-you/`); the site doesn't redirect (changed November 6, 2026 at the owner's request). When Dynamics reports success (`d365mkt-afterformsubmit` with `successful: true`), the script saves a one-time `abs_lead_pending` flag in session storage (form name and course only). FormLoader fires that event, and runs its listeners, before it sets `window.location.href` to the redirect URL, for both a redirect returned by the submission and one in the form's `data-redirecturl`, so the flag is always saved in time. The Thank You page sends `generate_lead` from the flag and deletes it, so the lead counts once and a reload, the back button or a direct visit never counts it. Flags older than 30 minutes are ignored. If session storage is unavailable, the event is sent before the page unloads instead.
  - Dynamics' redirect doesn't keep `?course=`, so the Thank You page takes the course from the flag (with `?course=` as a fallback).
  - Without the Dynamics redirect (or before it's published), Dynamics shows its own "Thank you for submitting the form." message in place of the form; the script announces and focuses it. A failed submission does the same with Dynamics' error message.
  - **Thank You page:** confirmation, **Browse Courses**, **View the Course Calendar** (portal), **Back to <course>** when the course name matches a course page, and abstraining@eagle.org for urgent questions. It doesn't promise a response time.
- The form's own CSS sets `body { background: #fff }`, redefines `--abs-blue` and similar on `:root` (unused by the site), and loads Montserrat from Google Fonts. None of these change how the site looks.
- Testing: never submit the live form from tests; each submission creates a real lead. The browser test answers the form's `/visits` call locally and aborts any other POST to Dynamics except `/lookup` (read-only dropdown values).

### Live class dates (Seertech feed)

- Feed: `https://portal.abs-training.com/ws/report/out/abs/CatalogObjectOfferingsOut?offset=1&limit=50&date_from=%25&available_only=Y&content_object_id=<course id>&p_region=gl&location=%25&offering_language=%25`. It is public, needs a course ID, and pages with `offset` and `hasMore`. There is no all-courses version of this feed (CatalogOut lists courses but not their dates), so the site has no combined class calendar; the portal's course calendar is linked instead.
- The portal firewall returns **403** to automated or headless browsers. Automated tests must send a normal desktop browser user agent.
- Rules the site applies:
  - `offeringType` `C` means Classroom. Do not use `contentType`; it is unreliable.
  - `isEOI` `Y` is a "Register Interest" entry, not a class. Offerings named `zzz_UAT…` are test data and are skipped.
  - `offeringType` `S` (self-paced, eLearning) and `H` (channel bundle) offerings are open all the time and are not listed as classes; the panel shows Enroll Now instead.
  - `openSeats` of 9999999 means unlimited (hidden); 5 or fewer shows "Only N seats left".
  - `location` is shown on each class so it matches the portal (`placeLabel` in `assets/js/course-offerings.js`, used by course pages and Featured Courses). Seertech room names are tidied: "ABS Training Virtual Classroom Greece" shows as "Virtual Classroom, Greece"; a class offered both ways ("ABS Training Classroom Singapore, ABS Training Virtual Classroom Singapore") shows as "Classroom or Virtual Classroom, Singapore" with a pin icon. Any other location is shown as written; a blank one shows just the format. Location is per class, so it is read live, not by the daily sync. As of December 2, 2026 one classroom class (Maritime Risk Assessment, 226074833) has no location on the portal.
  - Prices vary by region and currency, so they are not shown.
  - The feed labels China time "CST" (GMT+8), which US readers take as US Central, so times always show the GMT offset.
  - Requests time out after 10 seconds and show a "Dates Unavailable" message with a catalog link.
- Dates are shown in US format: "Dec 14–15, 2026", "Nov 30 – Dec 2, 2026". Times use AP style: "9 a.m. – 5 p.m. BRT (GMT−3)".

### Portal links used on the site

| Link | URL |
|---|---|
| Course Catalog (portal) | https://portal.abs-training.com/catalog/abs/region/gl/lang/en-us/ (linked from the on-site catalog, its empty and error states, and the Upcoming Classes error state; header, footer, home page and course breadcrumbs now go to `/courses/`) |
| Course Calendar | https://portal.abs-training.com/lmt/clmscoursecalendar.prMain?site=abs&in_language_logged_out=en-us&in_region=gl |
| Log In | https://portal.abs-training.com/lmt/xlr8login.login?site=abs&in_language_identifier=en-us&in_region=gl |
| Certificate verification (not linked anywhere now) | https://portal.abs-training.com/lmt/!clmscertificate.prVerify?site=abs&in_region=gl&in_lang=en-us |

Do not use the generic Seertech site `iplus`; its catalog is empty.

## Analytics and consent

### Accounts (created November 2, 2026)

- **Google Tag Manager:** account "ABS Training", container `abs-training.com`, ID **GTM-5W4KPWDJ**. Version 2 is published. It contains:
  - Google tag (G-0LT6YRRFZH) on all pages
  - GA4 event tag for course ecommerce events (`view_item`, `select_item`)
  - GA4 event tag for site actions (register, contact, outbound)
  - Conversion Linker (ready for Google Ads)
  - 9 data layer variables and 2 custom event triggers
- **Google Analytics 4:** account "ABS Training" (414411402), property "ABS Training (abs-training.com)" (561949337), web stream for https://abs-training.com, measurement ID **G-0LT6YRRFZH**. Central Time, USD, 14-month data retention. This is a separate account from the one used for the ABS careers page.
- Custom dimensions (event scope): Course ID, Course name, Offering ID, Class date, Class format, Link location, Link name.

### Events sent by the site

| Event | When | Details |
|---|---|---|
| `view_item` | Course page viewed | course ID, name, category |
| `select_content` | Home page Training by Industry tile clicked | `content_type` "industry", `content_id` (marine, offshore, government) |
| `select_item` | Course card clicked | course + list name: "Featured Courses" (home), "Course Catalog" (`/courses/`) or "Header Search" (a suggestion chosen in the header search box) |
| `search` | Catalog search, once typing pauses for 1.5 seconds or on submit (once per term); header search, when a search is sent to the catalog (Enter or "See all results"; never per keystroke) | search_term, link_location (`catalog` or `header`) |
| `register_click` | **Register** on a scheduled class, **Enroll Now** on an eLearning course, or **View the Learning Path** | course_id, course_name, offering_id, class_date, class_format ("eLearning" for Enroll Now and "Learning Path" for a path, with no class_date) |
| `register_interest_click` | **Register Interest** | course_id, course_name, offering_id |
| `generate_lead` | Contact Us form sent successfully, sent from the Thank You page (see Contact Us form) | form_name (`contact_us`), course_name when the visitor came from a course page, link_location `contact_form`. No personal data. |
| `contact_click` | Any email link (GA redacts the address). Since November 6, 2026 the Contact Us buttons go to `/contact/`, so this now fires only for the email links on the contact page and Cookie Policy. | link_location |
| `outbound_click` | Portal and other external links | link_name, link_url; the ABS family bar adds link_location "universal_nav" and link_name abs, abs_group or abs_wavesight (ABS Training is this site, so no event) |

Every click event includes `link_location` (header, footer, upcoming_classes, or the heading ID of the section or labelled aside, such as `contact-help-title` for the Contact Us sidebar, such as `results-title` for catalog results). On the course view page, `view_item` uses the course format as its category. Add `?track_debug=1` to any page URL to log events to the browser console.

`class_date` uses the same text shown on the page. It changed on November 3, 2026 from the feed's format ("14-15 Dec 2026") to US format ("Dec 14–15, 2026"), so older reports mix the two.

### Consent behavior

- The banner shows until the visitor chooses. **Accept All** and **Reject All** look identical; **Customize** offers Analytics and Advertising separately. The choice is stored in local storage (`abs_consent_v1`) and applied before GTM loads on later pages. The footer **Cookie Settings** button reopens it.
- Before a choice: EEA, UK and Switzerland default to denied (cookieless pings only). Elsewhere defaults to granted, except advertising is denied when the browser sends Global Privacy Control.
- Rejecting deletes existing `_ga`, `_gcl` cookies and Google's `_gcl_ls` storage; rejecting advertising also deletes the Dynamics `msdynmkt_` cookie.
- To turn all tracking off, set `analytics.gtm_id: ""` in `_config.yml`.

## Change history

| PR | Merged | Summary |
|---|---|---|
| [#1](https://github.com/mmiller-eagle-org/abs-training/pull/1) | Oct 28 | New "ABS & Affiliated Companies" nav logo, hero and section copy, redesigned footer |
| [#2](https://github.com/mmiller-eagle-org/abs-training/pull/2) | Oct 29 | Log In, Course Catalog and certificate links point to the Seertech portal |
| [#3](https://github.com/mmiller-eagle-org/abs-training/pull/3) | Oct 29 | Classroom vs Virtual label uses `offeringType` |
| [#4](https://github.com/mmiller-eagle-org/abs-training/pull/4) | Oct 29 | Converted to Jekyll; SEO course pages with live class dates, structured data, sitemap; Pages build check workflow |
| [#5](https://github.com/mmiller-eagle-org/abs-training/pull/5) | Oct 29 | Feed loader follows all result pages |
| [#6](https://github.com/mmiller-eagle-org/abs-training/pull/6) | Oct 29 | Nav logo links to the ABS Training home page |
| [#7](https://github.com/mmiller-eagle-org/abs-training/pull/7) | Nov 2 | Accessibility and mobile audit fixes: skip link, landmarks, phone/tablet menu, no sideways scroll, fixed 404 legal and subscribe links |
| [#8](https://github.com/mmiller-eagle-org/abs-training/pull/8) | Nov 2 | Home page simplified: centered hero, new featured six, static industry tiles, Government photo, How Can We Help cards, simpler footer; three new course pages |
| [#9](https://github.com/mmiller-eagle-org/abs-training/pull/9) | Nov 2 | GA4 through GTM, Consent Mode v2, cookie banner, site events |
| [#10](https://github.com/mmiller-eagle-org/abs-training/pull/10) | Nov 2 | Cookie Policy page; Search Courses and Course Calendar buttons; title-case buttons site-wide |
| [#11](https://github.com/mmiller-eagle-org/abs-training/pull/11) | Nov 3 | US date format; redesigned Upcoming Classes panel (12-hour times with GMT offset, weekday and length, seats, compact Register button, empty/error/loading states, screen-reader fixes, 10-second feed timeout); these notes |
| [#12](https://github.com/mmiller-eagle-org/abs-training/pull/12) | Nov 4 | On-site Course Catalog at `/courses/` with live search and format filter; a full page for all 56 courses generated from the portal by a daily sync workflow that commits to `main`; fallback course view; home hero search box; catalog links moved on site; self-paced Enroll Now; `search` event |
| [#13](https://github.com/mmiller-eagle-org/abs-training/pull/13) | Nov 4 | All 56 course pages come from the portal sync (the nine hand-written pages switched over, keeping their URLs); Featured Courses list moved to `_data/featured.yml`; home hero search box removed (Browse Courses is the red button again) |
| [#14](https://github.com/mmiller-eagle-org/abs-training/pull/14) | Nov 5 | Hero sentence: "training to help improve" (also the site description) |
| [#15](https://github.com/mmiller-eagle-org/abs-training/pull/15) | Nov 6 | Contact Us page at `/contact/` with the Dynamics 365 form; Contact Us links and course pages point to it; `generate_lead` event; Dynamics cookie tied to advertising consent; switched to form `86a9a3fa-…` |
| [#16](https://github.com/mmiller-eagle-org/abs-training/pull/16) | Nov 6 | Thank You page at `/contact/thank-you/` after a successful contact form submission (`generate_lead` sent from there); the form's two checkbox boxes line up with the fields |
| [#17](https://github.com/mmiller-eagle-org/abs-training/pull/17) | Nov 6 | The site no longer redirects after the contact form; Dynamics' form redirect URL does it. The lead flag carries the course to the Thank You page. |
| [#18](https://github.com/mmiller-eagle-org/abs-training/pull/18) | Nov 6 | Contact Us page sidebar with the How Can We Help cards (email card instead of Contact Us); nav "Support" renamed **Contact Us** and linked to `/contact/` |
| [#19](https://github.com/mmiller-eagle-org/abs-training/pull/19) | Nov 18 | Training by Industry: removed the Digital and Cyber tile and renamed Maritime to **Marine**; the three tiles sit in one row from tablet width up |
| [#20](https://github.com/mmiller-eagle-org/abs-training/pull/20) | Nov 18 | Industry filter on the Course Catalog (`?industry=`), Training by Industry tiles link to it; industries and starter course lists in `_data/industries.yml`; the sync reads portal Market Sector tags when they exist |
| [#21](https://github.com/mmiller-eagle-org/abs-training/pull/21) | Nov 18 | Course photos copied from the portal by the daily sync into `assets/images/courses/`, shown on course pages, catalog cards and Featured Courses |
| [#22](https://github.com/mmiller-eagle-org/abs-training/pull/22) | Nov 19 | ABS training graphics: header banner on the home hero, new Marine, Offshore and Government artwork on white tiles, Setting The Standard artwork, blue tile pattern on page headers, grey pattern behind Training by Industry and How Can We Help, colorful pattern behind the newsletter band; no images load from eagle.org or Unsplash any more |
| [#23](https://github.com/mmiller-eagle-org/abs-training/pull/23) | Nov 19 | Setting The Standard For Training: artwork on the left as the card's edge, white card body continuing to the right (stacked on tablets and phones) |
| [#24](https://github.com/mmiller-eagle-org/abs-training/pull/24) | Nov 19 | Color accents (option A): colorful-pattern heading bars and strips, ABS yellow Featured card tops; frosted-glass home hero panel |
| [#25](https://github.com/mmiller-eagle-org/abs-training/pull/25) | Nov 19 | Setting The Standard on phones and tablets: one white card with the artwork at its top (no empty space beside the slanted frame) |
| [#26](https://github.com/mmiller-eagle-org/abs-training/pull/26) | Dec 2 | Privacy Policy page at `/privacy/`: the ABS privacy policy from eagle.org plus the Google Analytics and Google ads opt-out sentence (Wrike "Update Training Privacy Policy"); footer and Cookie Policy link to it |
| [#27](https://github.com/mmiller-eagle-org/abs-training/pull/27) | Dec 2 | Header and footer logo: the ABS & Affiliated Companies Training wordmark; Log In moves into the phone menu below 640px; footer logo links to the training home page |
| [#28](https://github.com/mmiller-eagle-org/abs-training/pull/28) | Dec 2 | Contact Us page: removed the "Prefer Email?" card from the sidebar |
| [#29](https://github.com/mmiller-eagle-org/abs-training/pull/29) | Dec 2 | Portal test courses (titles ending in TEST) are skipped by the sync and the catalog; removed the live Process Safety Management TEST page |
| [#30](https://github.com/mmiller-eagle-org/abs-training/pull/30) | Dec 2 | Class locations match the portal: each class shows its Seertech location ("Virtual Classroom, Greece", "Classroom or Virtual Classroom, Singapore") on course pages and Featured Courses |
| [#31](https://github.com/mmiller-eagle-org/abs-training/pull/31) | Dec 3 | Header and content alignment: logo, page content and footer line up on one left edge, menu on the right edge, at every width (was a centered 1024px column); catalog shows three columns on wide screens |
| [#32](https://github.com/mmiller-eagle-org/abs-training/pull/32) | Dec 3 | Exact desktop edges: the logo's visible artwork and the Log In outline set the left and right edges; logo padding, Setting The Standard artwork (sideways from 1024px), industry cards, How Can We Help cards, footer Support links and the Thank You card now line up with them; `tests/edge_alignment.py` runs in the Pages build check |
| [#33](https://github.com/mmiller-eagle-org/abs-training/pull/33) | Dec 3 | Header search: a search box in the menu bar suggests courses as you type, from the course pages and the live portal feed; Enter or "See all results" opens the catalog search. On desktop the field springs open leftward in the bar over the menu links, with the page blurred and dimmed behind it |
| [#34](https://github.com/mmiller-eagle-org/abs-training/pull/34) | Dec 3 | Header search opens with a subtle settle instead of a bounce (overshoot about 0.6%, 0.32s ease-out) |
| [#35](https://github.com/mmiller-eagle-org/abs-training/pull/35) | Dec 3 | Test course allowlist (`_data/shown_test_courses.yml`), Process Safety Management TEST shown again; links in portal descriptions now carry over to course pages (http, https, mailto and tel only; external links open in a new tab) |
| [#36](https://github.com/mmiller-eagle-org/abs-training/pull/36) | Dec 3 | Formats are now Virtual Class, Classroom and Learning Path (`_data/formats.yml`); Self-Paced Online removed and kept dormant as eLearning; the sync recognises learning paths (format, description, portal link), which the December 3 refresh had labeled Virtual Class |
| [#37](https://github.com/mmiller-eagle-org/abs-training/pull/37) | Dec 3 | Process Safety Management TEST hidden again (removed from `_data/shown_test_courses.yml`; its page, photos and catalog entry deleted) |
| [#38](https://github.com/mmiller-eagle-org/abs-training/pull/38) | Dec 9 | Ready for Seertech's Market Sector: the sync and catalog read the content object attribute MarketSector (225723077), not the user attribute Market_Sector (225569412), from a CatalogOut column, the portal search, the course details attributes or the categories; each sync logs where it was found or that it isn't public yet (it isn't, December 3) |
| [#39](https://github.com/mmiller-eagle-org/abs-training/pull/39) | Dec 9 | ABS family bar above the header: ABS \| ABS Group › ABS Training (this site) \| ABS Wavesight, like Wavesight's own bar; at the top of the phone menu below 640px |
| [#40](https://github.com/mmiller-eagle-org/abs-training/pull/40) | Dec 10 | Newsroom page with the Elfsight blog widget and a hero banner slot for the graphics team; Newsroom in the header (from 1280px), phone menu and footer. Placeholder hero image until the final one arrives |
| newsroom intro | **open** | Newsroom intro line: "Stay updated with the latest news and insights from ABS Training." |

## Outstanding items

### Course catalog
- [ ] In GTM, send the new `search` event to GA4: add `search` to the site-actions trigger and a data layer variable for `search_term` (GA4 reports it as a built-in parameter). Until then it stays in the data layer only.
- [ ] Ask Seertech why 226074832 (Maritime Incident Investigation and Root Cause Analysis) is missing from the CatalogOut feed although it is in the portal catalog and has classes.
- [ ] Ask the portal team to add descriptions for 223753426 (ABS: Ammonia as Marine Fuel Introduction), 224892634 (ASC003) and 226417341 (Final Examination). The next daily sync picks them up.
- [ ] After merging, watch the first scheduled **Sync course catalog** run (Actions tab) and confirm it either reports "No catalog changes" or commits and the Pages build follows.
- [ ] Optional: review the topic tags chosen by `TAG_RULES` in `scripts/sync_catalog.py`, and the long portal descriptions used as summaries for a few courses (for example Classification Requirements of Underwater Submersibles).
- [ ] Review the starter industry lists in `_data/industries.yml` (which courses show under Marine, Offshore and Government).
- [ ] Ask Seertech to publish the content object attribute MarketSector (225723077) without login, either as a new column on the public CatalogOut report (for example `marketSector`, values like "Marine, Offshore") or in the course details page's content attributes, and to tell us the exact column or label name. No code change is needed when they do: the next sync logs where it found it. Check its values against `portal_names` in `_data/industries.yml` (Jennifer to confirm her team's values) and add any spelling the log lists as unmapped.
- [ ] In GTM, add `select_content` to the site-actions trigger (with `content_type` and `content_id`) if you want industry tile clicks in GA4.
- [ ] Optional: show each result's next class date in the catalog (one offerings-feed request per course, so load only the visible cards).


### Privacy Policy
- [ ] Replace the interim text in `_includes/privacy-policy-content.html` with the final version from Alex when it arrives, and update `last_updated` in `privacy.html`. The interim copy is eagle.org's policy as of December 2, 2026 (last updated February 23, 2022), plus the Google opt-out sentence at the end of its Cookies section. Its "cookie policy page" link points to this site's Cookie Policy.
- [ ] The Dynamics Contact Us form's own "Privacy Policy" link is set in the Dynamics form editor; point it to https://abs-training.com/privacy/ there if wanted.

### Contact Us form
- [ ] After merging, send **one real test** from https://abs-training.com/contact/ and confirm you land on the Thank You page, that `generate_lead` appears (use Tag Manager Preview mode or GA4 DebugView; `?track_debug=1` doesn't survive the Dynamics redirect), and that the lead arrives in Dynamics with Lead Source "Website", Topic "Training Solutions" and the ABSG Page URL. (abs-training.com is already allowed for external form hosting: the submit endpoint answers its CORS preflight.)
- [ ] In GTM, add `generate_lead` to the site-actions trigger (with data layer variables `form_name` and `course_name`), publish, then mark `generate_lead` as a **key event** in GA4 and use it as the Google Ads conversion for leads.
- [ ] In the Dynamics form editor (these can't be fixed from the website):
  - Leave the required "I acknowledge that ABS may contact me" box **unchecked** by default; a pre-checked required box isn't an active choice.
  - Add a visible required marker to that box's label and short help text under Country ("Start typing, then choose your country").
  - Remove placeholders that repeat the labels ("Business Email *") and fix input titles that don't match labels ("Account Name", "Description", "Field label"). The site script removes these after loading, but the source should be clean.
  - Add `autocomplete` values for name, email, phone, company and job title if the editor allows (the site adds them after loading).
  - Field borders (#999) are under 3:1; the site overrides them to #6B7280.
- [ ] Optional: the hidden "What type of organization do you represent?" (industrycode) field is not shown on this form; make it visible in Dynamics if you want visitors to answer it.

### Google Analytics
- [ ] In GA4 (Admin > Data display > Events), mark `register_click`, `register_interest_click` and `contact_click` as **key events**. They have been sending since November 2. (Add `generate_lead` too once its GTM trigger exists; see Contact Us form.)
- [ ] Add `portal.abs-training.com` to the GA4 web stream's domain list (Admin > Data streams > Configure tag settings > Configure your domains) so visits that continue to the portal are not counted as new sessions. This only matters once the portal also runs GTM (see Seertech below).
- [ ] Build saved reports or an exploration for Register clicks by course, class date, format and traffic source.

### Google Ads
- [ ] Create the Google Ads account (or use the ABS one) and link it to GA4 property 561949337.
- [ ] Turn on auto-tagging so ad clicks carry `gclid`. The Conversion Linker tag is already in GTM.
- [ ] Import `register_click` (and optionally `register_interest_click`) from GA4 as conversions, or add a Google Ads conversion tag in GTM on the same trigger.
- [ ] Point ads at course pages (`/courses/<name>/`), not the portal, so the visit and the Register click are measured.
- [ ] Tag non-Google campaigns (LinkedIn, email, newsletters) with `utm_source`, `utm_medium` and `utm_campaign`.
- [ ] Before running ads in the EU or UK, confirm with ABS legal that the custom banner is acceptable or whether a certified consent platform (for example Cookiebot, which eagle.org uses) is required.
- [ ] Note: the site measures the Register click, not the actual enrollment or payment, which happens on the portal. True conversions need the Seertech work below.

### Seertech portal
- [ ] When Seertech brings back self-paced courses as eLearning, check one course page shows eLearning and Enroll Now after the next sync (no code change needed; rename the label in `_data/formats.yml` if they use another name).
- [ ] Ask Seertech to add GTM container `GTM-5W4KPWDJ` to portal.abs-training.com and push `add_to_cart`, `sign_up` and `purchase` events. This allows real enrollment and revenue reporting and Google Ads conversion values.
- [ ] Optional: ask whether a public all-courses offerings feed (with dates) exists, which would allow a combined class calendar on the site. CatalogOut lists courses only.

### Newsroom
- [ ] Graphics team: deliver the hero banner master (3840 x 1440 px, sRGB JPG, no text; brief in the Newsroom section), then run `python scripts/newsroom_hero.py <file>` and commit the eight files in `assets/images/newsroom/`.
- [ ] Elfsight settings: posts are inset inside the widget's own card; set the layout to full width with no outer padding or background so the posts line up with the page edges, set the font to the site's (Montserrat) or "inherit" so it doesn't load Roboto, and add alt text to each post image if Elfsight allows (today it repeats the post title).
- [ ] Decide on consent: list the Elfsight cookies in the Cookie Policy (strictly necessary/functional) or load the widget only after consent. Recommendation in the change notes.
- [ ] Optional: add allowed domains in Elfsight (abs-training.com, www.abs-training.com) so the widget can't be embedded elsewhere; it works on any domain today.

### Legal, content and approvals
- [ ] ABS legal review of the Cookie Policy wording and of default-on tracking outside Europe.
- [ ] Confirm the General Dynamics NASSCO photo (Government tile) may be used on abs-training.com.
- [ ] Decide whether to re-add a "Verify a Certificate" link. It was replaced by Course Catalog in PR #8 and is not linked anywhere now.
- [ ] Optional: AP-style month abbreviations ("Sept.", "Nov."; March to July spelled out) instead of the current "Sep", "Nov".

### Accessibility follow-ups
- [ ] Buttons lose their outline in Windows high-contrast mode. A one-line change to `.btn` in `_includes/head.html` would fix every button; it was kept out of PR #11 because it affects the whole site.
- [ ] Test the Upcoming Classes panel with real screen readers (NVDA and JAWS on Windows, VoiceOver on Mac and iPhone). It has only been checked with automated tools and accessibility-tree inspection.
- [ ] Optional (AAA): have screen readers say time-zone names ("Brasília time") instead of spelling "B R T".
- [ ] Optional: a no-JavaScript message on course pages. Without JavaScript the panel stays on "Loading class dates…".

### Technical
- [ ] Tailwind runs from its in-browser CDN and fonts load from Google. A build step and self-hosted fonts would be faster and remove two third-party requests.
- [ ] The local test script `verify_tracking.py` still expects the old tracking-off build; 4 of its checks fail for that reason, not because of a site problem. Update it if it is reused.

## Testing reference

- **In the repo:** `tests/test_market_sector.py` (Market Sector rules in the sync and the catalog script, with sample CatalogOut, search and details-page shapes; no network; `python -m unittest discover -s tests -p "test_*.py"`, needs Node.js for the catalog half), `tests/search_animation.py` (the desktop search opens as one shape, frame by frame, at 1024–2560px; suggestions wait for the field) and `tests/edge_alignment.py` (desktop edges, see Site structure). Both need `pip install playwright pillow`. The Pages build check runs it on every pull request with Playwright's Chromium against the built site. Locally: `python tests/edge_alignment.py <site-preview folder> --channel msedge` (add `--axe <axe.min.js>` and `--shots <folder> --guides` for screenshots with the two edges drawn).

Test scripts and working files from the original chat are stored locally (not in the repo) at
`C:\Users\MAMILLER\.copilot\session-state\fa1f21b9-d2b0-4df4-a4f1-9dfb27363ed6\files\`:

- `audit\verify_consent.py`: 27 checks of the cookie banner and consent behavior (all passing on November 3).
- `audit\verify_tracking.py`: data layer event checks (see the note above).
- `audit\overflow.py`: no sideways scroll at 320–1280px.
- Course catalog: `C:\Users\MAMILLER\.copilot\session-state\b592b914-c422-41c0-976b-87ed7d76e88b\files\verify_catalog.py <site-preview folder> <screenshot folder>`. It routes `https://abs-training.com/**` to the built site so the live feeds' CORS rule applies, then checks search (including description text and course codes), filters, deep links, empty and error states, generated, featured, self-paced and no-description course pages, the Featured Courses list and hero, the fallback course view (simulated by removing a course from the page's course list), analytics events, keyboard order, axe-core, the header course links and their aria-current state, and 320px layouts (100 checks).
- Contact and Thank You pages: `...\files\verify_contact.py <site-preview folder> <screenshot folder>` (including the flag saved by a simulated success event and a manual move to the Thank You page standing in for the Dynamics redirect, one `generate_lead` per submission, no event on reload, direct visit or stale flag, no redirect on failure, box alignment at 320/390/1440px, and form loads, no cookies on load, consent switch, field clean-up, written errors and focus, course prefill, `generate_lead` from a simulated Dynamics event, result-message focus, 15-second fallback, Contact Us links, keyboard order, axe-core at desktop and 320px). It never submits.
- `gtm-abs-training-import.json`: a GTM container import file.

They use Playwright for Python with Microsoft Edge, and must set a normal browser user agent for the Seertech feed.
