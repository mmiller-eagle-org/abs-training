// Header search (_includes/header-search-form.html, in _includes/nav.html on every page): suggests courses as you type.
// ARIA 1.2 combobox with a listbox popup: focus stays in the text box and aria-activedescendant points at the
// highlighted suggestion.
//
// Data: assets/data/search.json (every course page, the featured list and the industries) merged with the live
// Seertech CatalogOut feed by assets/js/course-catalog.js, the same code the Course Catalog uses, so new portal
// courses appear and removed ones disappear without a code change, and test records (zzz…, …TEST) stay hidden.
// Nothing loads until the search box is first used. The feed is kept in sessionStorage for 15 minutes; if it is
// slow or fails, suggestions come from the course pages alone.
//
// Ranking (score() below): the title starts with the search > a whole word in the title > the start of a word in the
// title > the course code > the category tag or an industry (Marine, Offshore, Government) > the description and
// page text. Every search word must match somewhere. Simple plurals are folded ("audits" finds "auditor").
//
// Keys: Down/Up move through suggestions (and open them), Home/End jump while a suggestion is highlighted,
// Enter opens the highlighted course or searches the catalog (/courses/?q=), Escape closes the suggestions,
// then clears the text, then closes the desktop search (or the phone menu). Desktop: see "the field grows in the bar" below.
// Analytics: "search" (search_term) when a search is sent to the catalog; "select_item" with item_list_name
// "Header Search" when a suggestion is chosen. Nothing is sent while typing.
(function () {
    var forms = document.querySelectorAll('[data-header-search]');
    if (!forms.length || !window.Promise || !window.fetch) return;

    var FEED_KEY = 'abs_search_feed_v1';
    var FEED_TTL = 15 * 60 * 1000;
    var DEBOUNCE_MS = 150;
    var MAX_SUGGESTIONS = 6;
    var MAX_POPULAR = 4;
    var FEED_FIELDS = ['courseId', 'courseTitle', 'courseIdentifier', 'contentType', 'offeringType', 'shortDescription', 'courseDetailsURL'];

    var dataPromise = null;
    var courses = null;
    var featured = [];
    var industryLabels = {};
    var boxes = [];

    function el(tag, className, text) {
        var node = document.createElement(tag);
        if (className) node.className = className;
        if (text) node.textContent = text;
        return node;
    }

    function icon(name, className) {
        var node = el('span', 'material-symbols-outlined ' + className, name);
        node.setAttribute('aria-hidden', 'true');
        return node;
    }

    function quoted(text) {
        return '\u201c' + text + '\u201d';
    }

    function fold(text) {
        return String(text || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    }

    function words(text) {
        return fold(text).split(/[^\p{L}\p{N}]+/u).filter(Boolean);
    }

    // Light plural folding: "audits" -> "audit", "batteries" -> "battery", "classes" -> "class"
    function stem(w) {
        if (w.length > 4 && /ies$/.test(w)) return w.slice(0, -3) + 'y';
        if (w.length > 4 && /(sses|xes|ches|shes)$/.test(w)) return w.slice(0, -2);
        if (w.length > 3 && /s$/.test(w) && !/ss$/.test(w)) return w.slice(0, -1);
        return w;
    }

    function wholeWord(list, w) {
        var s = stem(w);
        return list.some(function (t) { return t === w || stem(t) === s; });
    }

    function wordStart(list, w) {
        var s = stem(w);
        return list.some(function (t) { return t.indexOf(s) === 0 || t.indexOf(w) === 0; });
    }

    function track(event, params, items) {
        try {
            if (window.absAnalytics) window.absAnalytics.track(event, params, items);
        } catch (e) {}
    }

    // ---------- Data ----------

    function loadScript(src) {
        return new Promise(function (resolve, reject) {
            if (window.absCatalog) return resolve();
            var s = document.createElement('script');
            s.src = src;
            s.onload = function () { resolve(); };
            s.onerror = reject;
            document.head.appendChild(s);
        });
    }

    function prepare(c) {
        var labels = (c.industries || []).map(function (id) { return industryLabels[id] || ''; }).join(' ');
        var titleWords = words(c.title);
        c.hs = {
            titleWords: titleWords,
            titleText: titleWords.join(' '),
            code: fold(c.code + ' ' + c.id).replace(/[^\p{L}\p{N}]+/gu, ''),
            topic: words(c.tag + ' ' + labels),
            text: words(c.description + ' ' + (c.search || '') + ' ' + c.formatText)
        };
        return c;
    }

    function setCourses(list) {
        courses = list.filter(function (c) { return c.onSite || window.absCatalog.isListedTitle(c.title); }).map(prepare);
        boxes.forEach(function (box) { box.refresh(); });
    }

    function readFeedCache() {
        try {
            var saved = JSON.parse(sessionStorage.getItem(FEED_KEY));
            if (saved && Date.now() - saved.t < FEED_TTL && Array.isArray(saved.items)) return saved.items;
        } catch (e) {}
        return null;
    }

    function writeFeedCache(items) {
        try {
            var slim = items.map(function (item) {
                var out = {};
                FEED_FIELDS.forEach(function (key) { if (item[key] !== undefined && item[key] !== null) out[key] = item[key]; });
                return out;
            });
            sessionStorage.setItem(FEED_KEY, JSON.stringify({ t: Date.now(), items: slim }));
        } catch (e) {}
    }

    function loadFeed(cat) {
        var cached = readFeedCache();
        if (cached) {
            setCourses(cat.merge(cached));
            return;
        }
        cat.loadFeed().then(function (items) {
            writeFeedCache(items);
            setCourses(cat.merge(items));
        }, function () {
            // Course pages alone are already shown; nothing more to do
        });
    }

    function load(form) {
        if (dataPromise) return dataPromise;
        var siteData = fetch(form.getAttribute('data-search-data'))
            .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
            .catch(function () { return null; });
        dataPromise = Promise.all([loadScript(form.getAttribute('data-catalog-script')), siteData])
            .then(function (results) {
                var cat = window.absCatalog;
                var data = results[1] || {};
                featured = (data.featured || []).map(String);
                (data.industries || []).forEach(function (i) { industryLabels[i.id] = i.label; });
                cat.useSiteCourses(data.courses || []);
                setCourses(cat.merge([]));
                loadFeed(cat);
            })
            .catch(function () {
                courses = [];
                boxes.forEach(function (box) { box.refresh(); });
            });
        return dataPromise;
    }

    // ---------- Matching ----------

    // 0 = no match. Every search word must match somewhere; the weakest word sets the level.
    function score(c, query, qw) {
        var h = c.hs;
        var compact = query.replace(/[^\p{L}\p{N}]+/gu, '');
        var codeHit = compact.length >= 3 && h.code.indexOf(compact) !== -1;
        var lowest = 99, sum = 0;
        for (var i = 0; i < qw.length; i++) {
            var w = qw[i], level = 0;
            if (wholeWord(h.titleWords, w)) level = 5;
            else if (wordStart(h.titleWords, w)) level = 4;
            else if (codeHit || (w.length >= 3 && h.code.indexOf(w) !== -1)) level = 3;
            else if (w.length >= 2 && (wholeWord(h.topic, w) || wordStart(h.topic, w))) level = 2;
            else if (wholeWord(h.text, w) || (w.length >= 3 && wordStart(h.text, w))) level = 1;
            if (!level) return 0;
            lowest = Math.min(lowest, level);
            sum += level;
        }
        var phrase = qw.join(' ');
        var bonus = h.titleText === phrase ? 200 : h.titleText.indexOf(phrase) === 0 ? 100 : 0;
        return bonus + lowest * 10 + sum / qw.length;
    }

    function search(query) {
        var qw = words(query);
        var found = [];
        courses.forEach(function (c) {
            var s = score(c, fold(query), qw);
            if (s) found.push({ course: c, score: s });
        });
        found.sort(function (a, b) { return b.score - a.score || window.absCatalog.byTitle(a.course, b.course); });
        return found.map(function (f) { return f.course; });
    }

    function popular() {
        var byId = {};
        courses.forEach(function (c) { byId[c.id] = c; });
        return featured.map(function (id) { return byId[id]; }).filter(Boolean).slice(0, MAX_POPULAR);
    }

    // The title with each word that matches the search underlined (styling only; the text read aloud is unchanged)
    function titleNode(title, qw) {
        var node = el('span', 'block font-bold leading-snug text-abs-blue');
        title.split(/([^\p{L}\p{N}]+)/u).forEach(function (part) {
            if (!part) return;
            var f = fold(part);
            var hit = qw.length && /[\p{L}\p{N}]/u.test(part) && qw.some(function (w) {
                return f === w || stem(f) === stem(w) || f.indexOf(stem(w)) === 0 || f.indexOf(w) === 0;
            });
            node.appendChild(hit ? el('span', 'underline decoration-abs-red decoration-2 underline-offset-[3px]', part) : document.createTextNode(part));
        });
        return node;
    }

    // ---------- One search box ----------

    function SearchBox(form) {
        var input = form.querySelector('[data-search-input]');
        var popup = form.querySelector('[data-search-popup]');
        var list = form.querySelector('[data-search-list]');
        var heading = form.querySelector('[data-search-heading]');
        var message = form.querySelector('[data-search-message]');
        var statusNode = form.querySelector('[data-search-status]');
        var catalogUrl = form.getAttribute('action');
        var idBase = input.id.replace(/-input$/, '');
        var panel = form.closest('#header-search-panel');
        var options = [];
        var active = -1;
        var showPopular = false;
        var renderTimer, announceTimer, lastAnnounced = '';

        function isOpen() {
            return !popup.hidden;
        }

        function announce(text) {
            clearTimeout(announceTimer);
            if (text === lastAnnounced) return;
            announceTimer = setTimeout(function () {
                lastAnnounced = text;
                statusNode.textContent = text;
            }, 400);
        }

        function close() {
            clearTimeout(announceTimer);
            popup.hidden = true;
            input.setAttribute('aria-expanded', 'false');
            input.removeAttribute('aria-activedescendant');
            active = -1;
            showPopular = false;
            statusNode.textContent = '';
            lastAnnounced = '';
        }

        function open() {
            popup.hidden = false;
            input.setAttribute('aria-expanded', 'true');
        }

        function setActive(i) {
            if (active >= 0 && options[active]) {
                options[active].el.setAttribute('aria-selected', 'false');
                options[active].el.classList.remove('bg-[#E6EAEF]', 'outline', 'outline-2', '-outline-offset-2', 'outline-abs-blue');
            }
            active = i;
            if (i < 0 || !options[i]) {
                active = -1;
                input.removeAttribute('aria-activedescendant');
                return;
            }
            var node = options[i].el;
            node.setAttribute('aria-selected', 'true');
            node.classList.add('bg-[#E6EAEF]', 'outline', 'outline-2', '-outline-offset-2', 'outline-abs-blue');
            input.setAttribute('aria-activedescendant', node.id);
            node.scrollIntoView({ block: 'nearest' });
        }

        function addOption(content, action, extraClass) {
            var roomy = form.hasAttribute('data-menu-search');
            var node = el('div', 'flex cursor-pointer items-start gap-3 px-4 hover:bg-gray-50 ' + (roomy ? 'min-h-[56px] py-3 ' : 'min-h-[48px] py-2.5 ') + (extraClass || ''));
            node.id = idBase + '-option-' + options.length;
            node.setAttribute('role', 'option');
            node.setAttribute('aria-selected', 'false');
            content.forEach(function (child) { node.appendChild(child); });
            list.appendChild(node);
            options.push({ el: node, action: action });
        }

        function courseOption(c, qw) {
            var body = el('span', 'min-w-0 flex-1');
            body.appendChild(titleNode(c.title, qw));
            var meta = [c.tag, c.formatText, c.duration].filter(Boolean);
            if (meta.length) {
                var line = el('span', 'mt-0.5 block text-xs font-medium text-gray-600');
                meta.forEach(function (part, i) {
                    if (i) {
                        line.appendChild(el('span', 'mx-1.5', '\u00b7')).setAttribute('aria-hidden', 'true');
                        line.appendChild(el('span', 'sr-only', ', '));
                    }
                    line.appendChild(document.createTextNode(part));
                });
                body.appendChild(el('span', 'sr-only', ', '));
                body.appendChild(line);
            }
            addOption([icon('school', 'mt-0.5 text-[20px] text-abs-blue-mid'), body], { type: 'course', course: c });
        }

        function linkOption(text, action) {
            addOption([icon(action.type === 'all' ? 'search' : 'menu_book', 'mt-px text-[20px]'), el('span', 'min-w-0 flex-1 font-bold', text),
                icon('arrow_forward', 'mt-px text-[18px]')], action, 'border-t border-gray-200 text-abs-red-dark');
        }

        function render(force) {
            clearTimeout(renderTimer);
            if (force) showPopular = true;
            if (!courses) {
                if (document.activeElement === input) load(form);
                return;
            }
            var query = input.value.trim();
            var qw = words(query);
            var keep = active >= 0 && options[active] ? options[active].el.getAttribute('data-key') : null;
            list.textContent = '';
            options = [];
            active = -1;
            input.removeAttribute('aria-activedescendant');
            heading.hidden = true;
            message.hidden = true;

            if (!qw.length) {
                var picks = showPopular ? popular() : [];
                if (!picks.length) { close(); return; }
                heading.textContent = 'Popular courses';
                heading.hidden = false;
                list.setAttribute('aria-label', 'Popular courses');
                picks.forEach(function (c) { courseOption(c, []); });
                open();
                announce('Popular courses, ' + picks.length + ' suggestions available.');
            } else {
                var found = search(query);
                list.setAttribute('aria-label', 'Course suggestions');
                if (found.length) {
                    found.slice(0, MAX_SUGGESTIONS).forEach(function (c) { courseOption(c, qw); });
                    var shown = Math.min(found.length, MAX_SUGGESTIONS);
                    linkOption(found.length > shown ? 'See all ' + found.length + ' results for ' + quoted(query) : 'See all results for ' + quoted(query), { type: 'all' });
                    announce(shown === 1 ? '1 suggestion available.' : shown + ' suggestions available.');
                } else {
                    message.textContent = courses.length ? 'No courses match ' + quoted(query) + '.' : 'Course suggestions are not available right now.';
                    message.hidden = false;
                    var label = courses.length ? 'Browse the full catalog' : 'Search the catalog for ' + quoted(query);
                    linkOption(label, { type: courses.length ? 'catalog' : 'all' });
                    announce(message.textContent + ' ' + label + ' is available.');
                }
                open();
            }
            options.forEach(function (o, i) {
                var key = o.action.type === 'course' ? 'c' + o.action.course.id : o.action.type;
                o.el.setAttribute('data-key', key);
                if (keep && key === keep) setActive(i);
            });
        }

        function goTo(url) {
            window.location.href = url;
        }

        function submitSearch() {
            var term = input.value.trim().slice(0, 100);
            if (!term) { goTo(catalogUrl); return; }
            track('search', { search_term: term, link_location: 'header' });
            try { sessionStorage.setItem('abs_header_search', term.toLowerCase()); } catch (e) {}
            goTo(catalogUrl + '?q=' + encodeURIComponent(term));
        }

        function choose(i) {
            var o = options[i];
            if (!o) return;
            if (o.action.type === 'course') {
                var c = o.action.course;
                track('select_item', { item_list_name: 'Header Search', link_location: 'header' },
                    [window.absAnalytics ? window.absAnalytics.courseItem({ id: c.id, name: c.title, category: c.tag || undefined }) : {}]);
                goTo(c.url);
            } else if (o.action.type === 'all') {
                submitSearch();
            } else {
                goTo(catalogUrl);
            }
        }

        input.addEventListener('focus', function () {
            load(form).then(function () {
                if (document.activeElement === input && input.value.trim() && !isOpen()) render();
            });
        });
        // Tapping or clicking the box shows popular courses; tabbing into it does not open anything
        input.addEventListener('pointerdown', function () {
            if (!isOpen() && !input.value.trim()) load(form).then(function () { if (document.activeElement === input) render(true); });
        });
        var clearButton = form.querySelector('[data-search-clear]');
        function syncClear() { if (clearButton) clearButton.hidden = !input.value; }
        if (clearButton) {
            clearButton.addEventListener('click', function () {
                input.value = '';
                syncClear();
                close();
                input.focus();
            });
        }
        input.addEventListener('input', function () {
            syncClear();
            clearTimeout(renderTimer);
            renderTimer = setTimeout(function () { render(); }, DEBOUNCE_MS);
        });
        input.addEventListener('keydown', function (e) {
            var key = e.key;
            if (key === 'ArrowDown' || key === 'ArrowUp') {
                e.preventDefault();
                if (e.altKey) {
                    if (key === 'ArrowDown' && !isOpen()) render(true);
                    else if (key === 'ArrowUp') close();
                    return;
                }
                if (!isOpen()) {
                    load(form).then(function () {
                        render(true);
                        if (options.length) setActive(key === 'ArrowDown' ? 0 : options.length - 1);
                    });
                    return;
                }
                if (!options.length) return;
                if (key === 'ArrowDown') setActive(active + 1 < options.length ? active + 1 : 0);
                else setActive(active <= 0 ? options.length - 1 : active - 1);
            } else if ((key === 'Home' || key === 'End') && isOpen() && active >= 0) {
                e.preventDefault();
                setActive(key === 'Home' ? 0 : options.length - 1);
            } else if (key === 'Enter') {
                if (isOpen() && active >= 0) {
                    e.preventDefault();
                    choose(active);
                }
            } else if (key === 'Escape') {
                if (isOpen()) {
                    e.preventDefault();
                    e.stopPropagation();
                    close();
                } else if (input.value) {
                    e.preventDefault();
                    e.stopPropagation();
                    input.value = '';
                    syncClear();
                } else if (panel) {
                    e.preventDefault();
                    e.stopPropagation();
                    setPanel(false, true);
                }
                // In the phone menu, Escape on an empty box falls through and closes the menu (_includes/nav.html)
            } else if (key === 'Tab') {
                close();
            }
        });
        form.addEventListener('submit', function (e) {
            e.preventDefault();
            submitSearch();
        });
        // Keep focus in the text box while a suggestion is clicked or tapped
        popup.addEventListener('mousedown', function (e) { e.preventDefault(); });
        list.addEventListener('click', function (e) {
            var node = e.target.closest('[role="option"]');
            if (!node) return;
            for (var i = 0; i < options.length; i++) if (options[i].el === node) choose(i);
        });
        form.addEventListener('focusout', function (e) {
            if (!e.relatedTarget || !form.contains(e.relatedTarget)) close();
        });
        document.addEventListener('pointerdown', function (e) {
            if (isOpen() && !form.contains(e.target)) close();
        });

        return {
            input: input,
            close: close,
            showPopular: function () { load(form).then(function () { if (document.activeElement === input) render(true); }); },
            refresh: function () { if (document.activeElement === input && (isOpen() || input.value.trim())) render(); }
        };
    }

    Array.prototype.forEach.call(forms, function (form) { boxes.push(new SearchBox(form)); });

    // ---------- Desktop: the field grows in the bar ----------
    // Opening: the field grows leftward over the menu links (which fade out and become inert), the page behind the bar
    // blurs and dims under a scrim, and the page itself (main, footer, cookie banner, skip link) becomes inert and stops
    // scrolling, so focus can only move between the logo, the search field, the button, Course Catalog and Log In.
    // Escape (from anywhere), the button or a click on the scrim closes it and returns focus to the button.

    var toggle = document.querySelector('[data-search-toggle]');
    var panel = document.getElementById('header-search-panel');
    var panelBox = panel && boxes.filter(function (b) { return panel.contains(b.input); })[0];
    var row = document.querySelector('[data-nav-row]');
    var links = document.querySelector('[data-nav-links]');
    var scrim = document.querySelector('[data-search-scrim]');
    var logo = row && row.querySelector('a[aria-label]');
    var root = document.documentElement;
    var barOpen = false;
    var popularTimer;
    // The gap kept clear between the logo and the field, so the stretch (2% of the field) never reaches the logo
    // (at most; at 1024px the links start closer to the logo, so the field starts at the first link)
    var LOGO_GAP = 48;

    // The field spans from just after the logo (or from the first link, if that is closer) to the search button's right
    // edge, so its red Search button sits exactly where the search button was
    function place() {
        var r = row.getBoundingClientRect(), l = logo.getBoundingClientRect(), b = toggle.getBoundingClientRect();
        var start = Math.min(l.right + LOGO_GAP, links.getBoundingClientRect().left);
        panel.style.setProperty('--hs-left', Math.floor(start - r.left) + 'px');
        panel.style.setProperty('--hs-right', Math.round(r.right - b.right) + 'px');
    }

    function behind() {
        return [document.querySelector('body > [data-universal-nav]'), document.getElementById('main'), document.querySelector('body > footer'), document.getElementById('consent-banner'),
            document.querySelector('a[href="#main"]'), links].filter(Boolean);
    }

    function setInert(on) {
        behind().forEach(function (el) {
            if (on) {
                el.setAttribute('inert', '');
                el.setAttribute('aria-hidden', 'true');
            } else {
                el.removeAttribute('inert');
                el.removeAttribute('aria-hidden');
            }
        });
    }

    function setPanel(open, returnFocus) {
        if (!toggle || !panel || !panelBox) return;
        clearTimeout(popularTimer);
        if (open === barOpen) {
            if (open) panelBox.input.focus({ preventScroll: true });
            return;
        }
        barOpen = open;
        toggle.setAttribute('aria-expanded', String(open));
        toggle.querySelector('[data-search-toggle-icon]').textContent = open ? 'close' : 'search';
        if (open) {
            place();
            root.classList.add('search-open');
            toggle.setAttribute('inert', '');
            // scrollbar-gutter: stable (head.html) keeps the page from shifting when the scrollbar goes
            root.style.overflow = 'hidden';
            setInert(true);
            panelBox.input.focus({ preventScroll: true });
            // Suggestions (popular courses at first) appear only once the field has finished growing
            panel.classList.add('is-growing');
            var field = panel.querySelector('[data-search-field]');
            var grown = function (e) {
                if (e && (e.target !== field || e.propertyName !== 'clip-path')) return;
                field.removeEventListener('transitionend', grown);
                clearTimeout(popularTimer);
                panel.classList.remove('is-growing');
                if (barOpen) panelBox.showPopular();
            };
            field.addEventListener('transitionend', grown);
            // Backup in case transitionend doesn't arrive: wait for the field's own animations (which follow any slowed
            // or skipped animation), or 1.5 seconds where those can't be read
            void getComputedStyle(field).clipPath;
            var anims = field.getAnimations ? field.getAnimations().filter(function (a) { return a.transitionProperty === 'clip-path'; }) : null;
            if (anims && anims.length) Promise.all(anims.map(function (a) { return a.finished; })).then(function () { grown(); }, function () {});
            else popularTimer = setTimeout(grown, anims ? 0 : 1500);
        } else {
            panelBox.close();
            panel.classList.remove('is-growing');
            root.classList.remove('search-open');
            toggle.removeAttribute('inert');
            root.style.overflow = '';
            setInert(false);
            if (returnFocus) toggle.focus({ preventScroll: true });
        }
    }

    if (toggle && panel && panelBox && row && logo) {
        toggle.addEventListener('click', function () { setPanel(!barOpen); });
        // Load the data as soon as someone points at or focuses the button, so suggestions are ready on open
        ['pointerenter', 'focus'].forEach(function (type) {
            toggle.addEventListener(type, function () { load(panel.querySelector('[data-header-search]')); }, { once: true });
        });
        if (scrim) scrim.addEventListener('click', function () { setPanel(false, true); });
        var closeButton = panel.querySelector('[data-search-close]');
        if (closeButton) closeButton.addEventListener('click', function () { setPanel(false, true); });
        document.addEventListener('keydown', function (e) {
            if (e.key === 'Escape' && barOpen) {
                e.preventDefault();
                setPanel(false, true);
            }
        });
        window.addEventListener('resize', function () { if (barOpen) place(); });
        window.matchMedia('(min-width: 1024px)').addEventListener('change', function (mq) { if (!mq.matches) setPanel(false); });
    }
})();
