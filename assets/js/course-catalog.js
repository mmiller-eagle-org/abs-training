// Course list for the on-site catalog (/courses/) and course view (/courses/view/): the site's course pages
// (_courses/, all generated from the portal every day by scripts/sync_catalog.py), merged
// with the Seertech public CatalogOut feed so a course added on the portal since the last sync still appears
// (linked to /courses/view/). The feed allows abs-training.com by CORS and needs no login.
(function () {
    var FEED = 'https://portal.abs-training.com/ws/report/out/abs/CatalogOut';
    var VIEW_PATH = '/courses/view/';
    var PAGE_SIZE = 100;
    var MAX_PAGES = 10;
    // A stalled feed would otherwise leave "Loading courses…" on screen forever
    var TIMEOUT_MS = 10000;

    // Formats, their labels and icons come from _data/formats.yml (window.absFormats, set in _includes/head.html)
    var SETTINGS = window.absFormats || { formats: [
        { id: 'virtual', label: 'Virtual Class', icon: 'laptop_windows', show: 'always' },
        { id: 'classroom', label: 'Classroom', icon: 'groups', show: 'always' },
        { id: 'path', label: 'Learning Path', icon: 'route', show: 'always' },
        { id: 'elearning', label: 'eLearning', icon: 'play_circle', show: 'when-used' }
    ], aliases: { online: 'elearning', bundle: 'path' } };
    var FORMATS = {};
    var FORMAT_ORDER = [];
    SETTINGS.formats.forEach(function (f) { FORMATS[f.id] = f; FORMAT_ORDER.push(f.id); });
    var ALIASES = SETTINGS.aliases || {};
    // Card photo for courses without their own (portal photos are copied to assets/images/courses/ by the sync)
    var DEFAULT_IMAGE = '/assets/images/course-default.jpg';

    // offeringType LP = learning path ("Learning Pathway"), H = channel (an older bundle of courses, also a path),
    // S = self-paced online (eLearning)
    function feedFormat(item) {
        var type = item.contentType || '';
        if (item.offeringType === 'LP' || item.offeringType === 'H' || /learning\s*path|channel/i.test(type)) return 'path';
        if (item.offeringType === 'S' || /online|e-?learning|self-paced/i.test(type)) return 'elearning';
        if (/classroom/i.test(type)) return 'classroom';
        return 'virtual';
    }

    // Course pages state their format in words (the labels in _data/formats.yml), such as "Classroom and Virtual Class"
    function siteFormats(text) {
        var has = function (id) { return FORMATS[id] && text.toLowerCase().indexOf(FORMATS[id].label.toLowerCase()) !== -1; };
        if (has('path') || /bundle/i.test(text)) return ['path'];
        if (has('elearning') || /self-paced|online/i.test(text)) return ['elearning'];
        var list = [];
        if (has('virtual')) list.push('virtual');
        if (has('classroom')) list.push('classroom');
        return list.length ? list : ['virtual'];
    }

    // A ?format= value, including old ones (online, bundle), as a format id, or '' if unknown
    function formatId(value) {
        value = ALIASES[value] || value;
        return FORMATS[value] ? value : '';
    }

    // Most feed records have no description; placeholders such as "This course is about..." are left out
    function usefulDescription(text) {
        text = (text || '').replace(/\s+/g, ' ').trim();
        return text.length >= 40 && !/(\.\.\.|\u2026)$/.test(text) ? text : '';
    }

    // Every feed record is listed, matching the portal catalog, except test data: titles starting zzz (zzz_UAT…)
    // or ending in the word TEST (the same rule as is_test in scripts/sync_catalog.py). A test course listed in
    // _data/shown_test_courses.yml gets a course page from the sync, and course pages are always listed.
    function isListedTitle(title) {
        title = String(title || '').trim();
        return !!title && !/^zzz/i.test(title) && !/\bTEST$/i.test(title);
    }

    function isListed(item) {
        return item.courseId && isListedTitle(item.courseTitle);
    }

    function viewUrl(id) {
        return VIEW_PATH + '?id=' + encodeURIComponent(id);
    }

    // On-site course pages, written into the page as JSON by _includes/site-courses-json.html. Pages without
    // that JSON (the header search on every page) pass the same list in with useSiteCourses().
    var suppliedCourses = null;
    function siteCourses() {
        var node = document.getElementById('site-courses');
        var list = suppliedCourses || [];
        if (node) {
            try { list = JSON.parse(node.textContent); } catch (e) { list = []; }
        }
        return list.filter(function (c) { return c && c.id && c.title; }).map(function (c) {
            return {
                id: String(c.id), title: c.title, description: c.description || '', tag: c.tag || '',
                duration: c.duration || '', formats: siteFormats(c.format || ''), formatText: c.format || '',
                url: c.url, onSite: true, inFeed: false, code: c.code || '', detailsUrl: '', search: c.search || '',
                industries: Array.isArray(c.industries) ? c.industries : [],
                image: c.image || DEFAULT_IMAGE
            };
        });
    }

    // Market Sector (_data/market_sector.yml, window.absMarketSector from _includes/head.html), with the same rules as
    // scripts/sync_catalog.py: a course the sync hasn't copied yet gets its industries from a CatalogOut column for the
    // content object attribute MarketSector (225723077) once Seertech publishes one. The user attribute Market_Sector
    // (225569412) is never read. Values are matched to each industry's portal_names; unmatched values are ignored.
    var SECTOR = window.absMarketSector || null;

    function sectorNorm(text) {
        return String(text == null ? '' : text).toLowerCase().replace(/&/g, ' and ').replace(/[^a-z0-9]+/g, ' ').trim();
    }

    // 3 = the attribute's id, 2 = its name or label (MarketSector, marketSector, market_sector), 1 = any other
    // "sector"/"industry" name, 0 = no match
    function sectorMatch(name) {
        name = String(name == null ? '' : name).trim();
        if (!SECTOR || !name || name.indexOf(SECTOR.ignore.id) !== -1 || name === SECTOR.ignore.name) return 0;
        if (name.indexOf(SECTOR.attribute.id) !== -1) return 3;
        var squashed = sectorNorm(name).replace(/ /g, '');
        if (squashed === sectorNorm(SECTOR.attribute.name).replace(/ /g, '') ||
            squashed === sectorNorm(SECTOR.attribute.label).replace(/ /g, '')) return 2;
        return /sector|industr/i.test(name) ? 1 : 0;
    }

    // "Marine, Offshore", "Marine; Offshore", "Marine | Offshore", a list, or objects such as { name: "Marine" }
    function sectorValues(value) {
        if (value == null) return [];
        if (Array.isArray(value)) {
            return value.reduce(function (all, v) { return all.concat(sectorValues(v)); }, [])
                .filter(function (v, i, list) { return list.indexOf(v) === i; });
        }
        if (typeof value === 'object') value = value.value || value.name || value.label || value.text || '';
        return String(value).split(/[,;|]/).map(function (v) { return v.trim(); }).filter(Boolean);
    }

    // The feed column that best matches the attribute, or '' when there is none
    function sectorKey(items) {
        var keys = {};
        items.forEach(function (item) { Object.keys(item || {}).forEach(function (k) { keys[k] = true; }); });
        var best = '', score = 0;
        Object.keys(keys).sort().forEach(function (k) {
            var s = sectorMatch(k);
            if (s > score) { best = k; score = s; }
        });
        return best;
    }

    function feedIndustries(item, key) {
        if (!SECTOR || !key) return [];
        var values = sectorValues(item[key]).map(sectorNorm);
        return (SECTOR.industries || []).filter(function (industry) {
            return (industry.names || []).concat(industry.label).some(function (n) { return values.indexOf(sectorNorm(n)) !== -1; });
        }).map(function (industry) { return industry.id; });
    }

    function fromFeed(item, sectorColumn) {
        var format = feedFormat(item);
        var id = String(item.courseId);
        return {
            id: id, title: item.courseTitle.trim(), description: usefulDescription(item.shortDescription), tag: '',
            duration: '', formats: [format], formatText: FORMATS[format].label, url: viewUrl(id), onSite: false,
            inFeed: true, code: item.courseIdentifier && item.courseIdentifier !== id ? item.courseIdentifier : '',
            detailsUrl: item.courseDetailsURL || '', image: DEFAULT_IMAGE, industries: feedIndustries(item, sectorColumn)
        };
    }

    function byTitle(a, b) {
        return a.title.localeCompare(b.title, 'en', { sensitivity: 'base', numeric: true });
    }

    // offset is the 1-based record to start from; the feed sets hasMore when more records follow
    function fetchPages(params, offset, items, page, signal) {
        var url = FEED + '?offset=' + offset + '&limit=' + PAGE_SIZE + '&p_region=gl' + params;
        return fetch(url, signal ? { signal: signal } : undefined)
            .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
            .then(function (data) {
                var batch = (data && data.items) || [];
                items = items.concat(batch);
                if (data && data.hasMore && batch.length && page < MAX_PAGES) {
                    return fetchPages(params, offset + batch.length, items, page + 1, signal);
                }
                return items;
            });
    }

    // Times out after TIMEOUT_MS; an outer signal lets callers cancel a search that has been superseded
    function request(params, outer) {
        var controller = typeof AbortController === 'function' ? new AbortController() : null;
        var timer = controller && setTimeout(function () { controller.abort(); }, TIMEOUT_MS);
        if (controller && outer) {
            if (outer.aborted) controller.abort();
            else outer.addEventListener('abort', function () { controller.abort(); });
        }
        return fetchPages(params, 1, [], 1, controller && controller.signal).then(function (items) {
            clearTimeout(timer);
            return items;
        }, function (err) {
            clearTimeout(timer);
            throw err;
        });
    }

    // Every listed course, A to Z. Course pages win over feed records with the same ID. Courses that the
    // CatalogOut feed leaves out (such as 226074832) still appear, since the sync reads the portal's own search.
    function merge(feedItems) {
        var courses = siteCourses();
        var byId = {};
        var sectorColumn = sectorKey(feedItems);
        courses.forEach(function (c) { byId[c.id] = c; });
        feedItems.forEach(function (item) {
            var id = String(item.courseId);
            var known = byId[id];
            if (!known && !isListed(item)) return;
            if (known) {
                known.inFeed = true;
                known.detailsUrl = item.courseDetailsURL || '';
                return;
            }
            byId[id] = fromFeed(item, sectorColumn);
            courses.push(byId[id]);
        });
        return courses.sort(byTitle);
    }

    // The whole feed, unmerged (the header search caches it for the session)
    function loadFeed(signal) {
        return request('', signal);
    }

    function loadAll(signal) {
        return loadFeed(signal).then(merge);
    }

    function useSiteCourses(list) {
        suppliedCourses = Array.isArray(list) ? list : null;
    }

    function localOnly() {
        return siteCourses().sort(byTitle);
    }

    // The feed treats % as a wildcard and an unmatched quote as "match everything", so only letters,
    // digits, spaces and hyphens are sent
    function cleanQuery(text) {
        return String(text || '').replace(/[^\p{L}\p{N}\s-]/gu, ' ').replace(/\s+/g, ' ').trim();
    }

    // Course IDs whose title or portal description contains a search word. The feed matches whole words
    // only ("auditor", not "aud") and returns courses that contain any of the words.
    function searchIds(text, signal) {
        var keyword = cleanQuery(text);
        if (keyword.length < 3) return Promise.resolve([]);
        return request('&keyword=' + encodeURIComponent(keyword), signal).then(function (items) {
            return items.map(function (item) { return String(item.courseId); });
        });
    }

    function fold(text) {
        return String(text || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    }

    function terms(text) {
        return fold(cleanQuery(text)).split(' ').filter(Boolean);
    }

    // 1 = every word in the title, 2 = every word somewhere in what the site knows about the course (its page's
    // description, objectives, audience and skills), 0 = no match
    function matchRank(course, words) {
        if (!words.length) return 1;
        var has = function (haystack) { return words.every(function (w) { return haystack.indexOf(w) !== -1; }); };
        if (has(fold(course.title))) return 1;
        if (course.folded === undefined) {
            course.folded = fold([course.title, course.description, course.tag, course.formatText, course.code, course.id,
                course.search].join(' '));
        }
        var text = course.folded;
        return has(text) ? 2 : 0;
    }

    window.absCatalog = {
        formats: FORMATS, formatOrder: FORMAT_ORDER, formatId: formatId, loadAll: loadAll, localOnly: localOnly, searchIds: searchIds,
        terms: terms, matchRank: matchRank, cleanQuery: cleanQuery, viewUrl: viewUrl, byTitle: byTitle,
        loadFeed: loadFeed, merge: merge, useSiteCourses: useSiteCourses, fold: fold, isListedTitle: isListedTitle,
        sectorMatch: sectorMatch, sectorValues: sectorValues, sectorKey: sectorKey, feedIndustries: feedIndustries
    };
})();
