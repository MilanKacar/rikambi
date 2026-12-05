/* Rikambi search engine — shared by the homepage box and /pretraga/.
 *
 * Features:
 *  - lazy-loads /search-index.json once, then caches it
 *  - smart tokenizing: "golf 4 5" -> words [golf] AND numbers [4 OR 5]
 *  - synonym expansion (pezo -> peugeot, kocnice -> diskovi/plocice, ...)
 *  - diacritic folding (kocnice matches kočnice)
 *  - fuzzy fallback for typos (Levenshtein distance <= 2)
 *  - relevance scoring (all words must match; numbers within group OR)
 */
(function () {
  "use strict";

  var INDEX_URL = "/search-index.json";
  var _data = null;
  var _loading = null;

  function load() {
    if (_data) return Promise.resolve(_data);
    if (_loading) return _loading;
    _loading = fetch(INDEX_URL)
      .then(function (r) { return r.json(); })
      .then(function (j) {
        // Precompute a folded searchable string + alias-expanded string per item.
        j.items.forEach(function (it) {
          it._s = it.s || fold(it.t || "");
          it._aliases = expandAliases(it._s, j.aliases || {});
        });
        _data = j;
        return j;
      })
      .catch(function () { _data = { items: [], aliases: {} }; return _data; });
    return _loading;
  }

  function fold(s) {
    return String(s).toLowerCase()
      .replace(/č/g, "c").replace(/ć/g, "c")
      .replace(/š/g, "s").replace(/ž/g, "z").replace(/đ/g, "d");
  }

  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  // Build alias-expanded text for an item (so searching "kocnice" finds it).
  function expandAliases(foldedText, aliases) {
    var words = foldedText.split(/\s+/);
    var extra = [];
    words.forEach(function (w) {
      var a = aliases[w];
      if (a) extra = extra.concat(a.map(fold));
    });
    return extra.length ? foldedText + " " + extra.join(" ") : foldedText;
  }

  // Expand a single query token using aliases (both directions).
  function aliasTokens(token, aliases) {
    var out = [token];
    var a = aliases[token];
    if (a) a.forEach(function (x) { out.push(fold(x)); });
    return out;
  }

  function levenshtein(a, b) {
    if (a === b) return 0;
    var m = a.length, n = b.length;
    if (!m) return n;
    if (!n) return m;
    var prev = new Array(n + 1);
    for (var j = 0; j <= n; j++) prev[j] = j;
    for (var i = 1; i <= m; i++) {
      var cur = [i];
      for (var k = 1; k <= n; k++) {
        var cost = a[i - 1] === b[k - 1] ? 0 : 1;
        cur[k] = Math.min(prev[k] + 1, cur[k - 1] + 1, prev[k - 1] + cost);
      }
      prev = cur;
    }
    return prev[n];
  }

  // "golf 4 5" -> groups: [[golf], [4,5]] ; numbers OR together, words AND.
  function buildGroups(query, aliases) {
    var raw = fold(query).replace(/[.,/]/g, " ").split(/\s+/).filter(Boolean);
    var words = [], numbers = [];
    raw.forEach(function (w) {
      if (/^\d+[a-z]?$/.test(w)) numbers.push(w);
      else words.push(w);
    });
    var groups = words.map(function (w) { return aliasTokens(w, aliases); });
    if (numbers.length) groups.push(numbers);
    return { groups: groups, words: words, numbers: numbers };
  }

  function subsetMatch(haystack, token) {
    // substring first (fast), fuzzy fallback for longer tokens
    if (haystack.indexOf(token) !== -1) return 2;
    if (token.length >= 4) {
      var words = haystack.split(/\s+/);
      for (var i = 0; i < words.length; i++) {
        if (words[i].length >= 3 && levenshtein(words[i], token) <= 1) return 1;
        if (token.length >= 6 && levenshtein(words[i], token) <= 2) return 1;
      }
    }
    return 0;
  }

  function scoreItem(item, parsed) {
    var text = item._aliases;
    var total = 0;
    for (var g = 0; g < parsed.groups.length; g++) {
      var grp = parsed.groups[g];
      var best = 0;
      for (var t = 0; t < grp.length; t++) {
        var m = subsetMatch(text, grp[t]);
        if (m > best) best = m;
      }
      if (best === 0) return -1;   // this group did not match at all
      total += best;
    }
    return total;
  }

  function search(query, opts) {
    opts = opts || {};
    return load().then(function (data) {
      var q = (query || "").trim();
      if (q.length < 2) return [];
      var parsed = buildGroups(q, data.aliases);
      var hits = [];
      for (var i = 0; i < data.items.length; i++) {
        var sc = scoreItem(data.items[i], parsed);
        if (sc >= 0) hits.push({ item: data.items[i], score: sc });
      }
      hits.sort(function (a, b) { return b.score - a.score; });
      var lim = opts.limit || 60;
      return hits.slice(0, lim).map(function (h) { return h.item; });
    });
  }

  function resultHTML(items) {
    if (!items.length) {
      return '<p class="search-empty">Nema rezultata. Pokušajte drugu riječ ili nas pozovite na +387 65 030 222.</p>';
    }
    var html = items.map(function (d) {
      return '<a class="search-item" href="' + esc(d.u) + '">' +
        '<img src="' + esc(d.m) + '" alt="" loading="lazy" />' +
        '<span class="search-item-body"><span class="search-item-title">' + esc(d.t) + '</span>' +
        '<span class="search-item-price">' + esc(d.p) + '</span></span></a>';
    }).join("");
    html += '<a class="search-more" href="/pretraga/?q=' +
      encodeURIComponent((window.__rikambiLastQ || "")) + '">Vidi sve rezultate</a>';
    return html;
  }

  // Attach to a set of inputs (homepage box, header box).
  function attach(cfg) {
    var input = cfg.input, results = cfg.results;
    if (!input) return;
    var timer;
    input.addEventListener("input", function () {
      var q = input.value;
      window.__rikambiLastQ = q;
      clearTimeout(timer);
      timer = setTimeout(function () {
        search(q, { limit: cfg.limit || 10 }).then(function (items) {
          if (!q.trim() || q.trim().length < 2) {
            if (results) { results.hidden = true; results.innerHTML = ""; }
            return;
          }
          if (results) {
            results.innerHTML = resultHTML(items);
            results.hidden = false;
          }
        });
      }, 120);
    });
    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter" && !cfg.form) {
        e.preventDefault();
        window.location.href = "/pretraga/?q=" + encodeURIComponent(input.value);
      }
    });
    // close dropdown on outside click
    document.addEventListener("click", function (e) {
      if (results && !input.contains(e.target) && !results.contains(e.target)) {
        results.hidden = true;
      }
    });
  }

  window.RikambiSearch = { load: load, search: search, attach: attach, fold: fold };
})();
