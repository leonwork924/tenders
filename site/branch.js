/* Shared "your branch" context for every page.
 *   ?branch=AGS Madrid   -> that branch (and its country/region)
 *   ?country=ES          -> a country view (no branch identity, so no feedback)
 * The choice is remembered in this browser only (localStorage). No login:
 * the data is public, and the branch name is only used to label feedback.
 */
(function () {
  "use strict";
  var KEY = "tr_branch";
  var ctx = {branch: "", cc: "", countryName: "", region: "", dir: {}};

  var CKEY = "tr_country";
  function store(v, c) { try { if (v) localStorage.setItem(KEY, v); else localStorage.removeItem(KEY); if (c) localStorage.setItem(CKEY, c); else localStorage.removeItem(CKEY); } catch (e) {} }
  function stored() { try { return localStorage.getItem(KEY) || ""; } catch (e) { return ""; } }
  function storedCountry() { try { return localStorage.getItem(CKEY) || ""; } catch (e) { return ""; } }
  function norm(t) { return String(t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim(); }
  function lev(a, b) {
    var m = a.length, n = b.length, d = [], i, j;
    if (Math.abs(m - n) > 3) return 9;
    for (i = 0; i <= m; i++) d[i] = [i];
    for (j = 1; j <= n; j++) d[0][j] = j;
    for (i = 1; i <= m; i++) for (j = 1; j <= n; j++)
      d[i][j] = Math.min(d[i-1][j] + 1, d[i][j-1] + 1, d[i-1][j-1] + (a[i-1] === b[j-1] ? 0 : 1));
    return d[m][n];
  }
  /* Search: substring/all-token matches first; when fewer than 3, add fuzzy "did you mean" suggestions. */
  function search(dir, q) {
    var nq = norm(q), toks = nq.split(" ").filter(Boolean), items = [];
    Object.keys(dir).forEach(function (cc) {
      var c = dir[cc];
      items.push({type: "country", cc: cc, label: c.name, sub: "all branches · " + (c.region || ""), hay: norm(c.name + " " + cc + " " + (c.region || ""))});
      (c.branches || []).forEach(function (b) {
        items.push({type: "branch", cc: cc, branch: b, label: b, sub: c.name + (c.region ? " · " + c.region : ""), hay: norm(b + " " + c.name + " " + cc + " " + (c.region || ""))});
      });
    });
    if (!toks.length) return {hits: [], fuzzy: []};
    var hits = items.filter(function (it) { return toks.every(function (t) { return it.hay.indexOf(t) >= 0; }); });
    hits.sort(function (a, b) {
      var sa = (norm(a.label).indexOf(nq) === 0 ? 0 : 1) + (a.type === "country" ? 0.5 : 0), sb = (norm(b.label).indexOf(nq) === 0 ? 0 : 1) + (b.type === "country" ? 0.5 : 0);
      return sa - sb || a.label.localeCompare(b.label);
    });
    var fuzzy = [];
    if (hits.length < 3) {
      var seen = {}; hits.forEach(function (h) { seen[h.type + h.cc + (h.branch || "")] = 1; });
      items.forEach(function (it) {
        var key = it.type + it.cc + (it.branch || "");
        if (seen[key]) return;
        var words = it.hay.split(" "), best = 9;
        toks.forEach(function (t) { words.forEach(function (w) { var d = w.indexOf(t) === 0 ? 0 : lev(t, w); if (d < best) best = d; }); });
        if (best <= Math.max(1, Math.ceil(nq.length / 3)) && best < 3) fuzzy.push({it: it, d: best});
      });
      fuzzy.sort(function (a, b) { return a.d - b.d || (a.it.type === "country" ? 0 : 1) - (b.it.type === "country" ? 0 : 1) || a.it.label.localeCompare(b.it.label); });
      fuzzy = fuzzy.slice(0, 6).map(function (f) { return f.it; });
      // still nothing: offer the region's countries as a way in
      if (!hits.length && !fuzzy.length) fuzzy = items.filter(function (it) { return it.type === "country"; }).slice(0, 0);
    }
    return {hits: hits.slice(0, 10), fuzzy: fuzzy};
  }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

  function findBranch(dir, name, cc) {
    var low = String(name || "").toLowerCase();
    var keys = cc && dir[cc] ? [cc] : Object.keys(dir);
    for (var i = 0; i < keys.length; i++) {
      var list = dir[keys[i]].branches || [];
      for (var j = 0; j < list.length; j++) if (list[j].toLowerCase() === low) return {cc: keys[i], name: list[j]};
    }
    return null;
  }
  function findCountry(dir, v) {
    var low = String(v || "").toLowerCase();
    if (!low) return "";
    var up = low.toUpperCase();
    if (dir[up]) return up;
    for (var k in dir) if (dir[k].name.toLowerCase() === low) return k;
    return "";
  }

  function resolve(dir) {
    var q = new URLSearchParams(location.search);
    var b = q.get("branch") || "", c = findCountry(dir, q.get("country"));
    var hit = null;
    if (b) hit = findBranch(dir, b, c);
    else if (!c && stored()) hit = findBranch(dir, stored(), "");
    else if (!c && !q.get("country") && storedCountry() && dir[storedCountry()]) c = storedCountry();
    if (hit) { ctx.branch = hit.name; ctx.cc = hit.cc; store(hit.name, hit.cc); }
    else if (c) { ctx.cc = c; store("", c); }
    if (ctx.cc) { ctx.countryName = dir[ctx.cc].name; ctx.region = dir[ctx.cc].region || ""; }
    ctx.dir = dir;
  }

  function link(extra) {
    var q = new URLSearchParams(location.search);
    q.delete("country"); q.delete("branch");
    if (ctx.branch) q.set("branch", ctx.branch); else if (ctx.cc) q.set("country", ctx.cc);
    if (extra) Object.keys(extra).forEach(function (k) { q.set(k, extra[k]); });
    return location.origin + location.pathname + (q.toString() ? "?" + q.toString() : "");
  }

  function go(params) {
    var q = new URLSearchParams(location.search);
    q.delete("branch"); q.delete("country");
    Object.keys(params).forEach(function (k) { if (params[k]) q.set(k, params[k]); });
    location.search = q.toString();
  }

  var OK = "tr_ok";
  function okGet() { try { return localStorage.getItem(OK) || ""; } catch (e) { return ""; } }
  function okSet(v) { try { localStorage.setItem(OK, v); } catch (e) {} }
  function track(action) {
    if (!ctx.confirmed || !ctx.branch) return;
    try {
      fetch("/api/feedback?usage=1", {method: "POST", headers: {"Content-Type": "application/json"}, keepalive: true,
        body: JSON.stringify({branch: ctx.branch, country: ctx.countryName || "", action: action})}).catch(function () {});
    } catch (e) {}
  }
  function confirmBranch() {
    if (!ctx.branch) return;
    if (okGet() === ctx.branch) { ctx.confirmed = true; return; }
    var back = el("div", "bb-modal-back");
    var box = el("div", "bb-modal"); box.setAttribute("role", "dialog"); box.setAttribute("aria-modal", "true");
    box.appendChild(el("h2", "", "Please confirm your branch"));
    box.appendChild(el("p", "", "There is no login, so we just ask: are you working at this branch?"));
    box.appendChild(el("p", "bb-modal-name", ctx.branch + " (" + ctx.countryName + ")"));
    var yes = el("button", "bb-yes", "Yes, that's my branch"), no = el("button", "bb-no", "No, change it");
    var row = el("div", "bb-modal-btns"); row.appendChild(yes); row.appendChild(no); box.appendChild(row);
    box.appendChild(el("p", "bb-modal-note", "Your answers (interested, applied, won, comments) are shared with HQ under this branch name."));
    back.appendChild(box); document.body.appendChild(back); yes.focus();
    yes.addEventListener("click", function () { okSet(ctx.branch); ctx.confirmed = true; back.remove(); track("visit:" + location.pathname); });
    no.addEventListener("click", function () { store("", ctx.cc); okSet(""); back.remove(); var s = document.getElementById("branch-search"); if (s) { s.value = ""; s.focus(); } go({country: ctx.cc}); });
  }

  function render(dir) {
    var bar = document.getElementById("branch-bar");
    if (!bar) {
      bar = el("div"); bar.id = "branch-bar";
      var nav = document.querySelector("nav.site-tabs");
      if (nav && nav.parentNode) nav.parentNode.insertBefore(bar, nav.nextSibling); else document.body.insertBefore(bar, document.body.firstChild);
    }
    bar.className = "branch-bar";
    bar.textContent = "";
    var hero = !ctx.branch && !ctx.cc;
    if (hero) {
      bar.className = "branch-bar bb-hero";
      var h = el("div", "bb-hero-t");
      h.appendChild(el("div", "bb-hero-h", "👋 Start here: find your branch"));
      h.appendChild(el("div", "bb-hero-s", "30 seconds, no login. Type your city, country or company name."));
      var ul = el("div", "bb-hero-b");
      ["🎯 Tenders and events for your country", "👍 Tell HQ what is relevant to you", "📬 Weekly digest for your branch"].forEach(function (t) { ul.appendChild(el("span", "bb-chip", t)); });
      h.appendChild(ul);
      bar.appendChild(h);
    } else {
      bar.appendChild(el("span", "bb-label", ctx.branch ? "Your branch" : "Country view"));
      if (!ctx.branch) bar.appendChild(el("span", "bb-nudge", "Pick your branch to send feedback to HQ →"));
    }
    var wrap = el("div", "bb-search");
    var inp = el("input"); inp.type = "search"; inp.id = "branch-search"; inp.autocomplete = "off";
    inp.placeholder = ctx.branch ? ctx.branch : (ctx.cc ? "Country view: " + ctx.countryName + " - find my branch…" : "🔍 e.g. Madrid, Spain, Pelichet…");
    inp.setAttribute("aria-label", "Search your branch or country");
    var list = el("div", "bb-list"); list.hidden = true; list.setAttribute("role", "listbox");
    wrap.appendChild(inp); wrap.appendChild(list); bar.appendChild(wrap);
    var rows = [], active = -1;
    function pick(it) { if (it.type === "branch") { store(it.branch, it.cc); go({branch: it.branch, country: it.cc}); } else { store("", it.cc); go({country: it.cc}); } }
    function paint() {
      list.textContent = ""; rows = [];
      var r = search(dir, inp.value);
      function add(it, fuzzy) {
        var row = el("div", "bb-opt" + (fuzzy ? " fz" : "")); row.setAttribute("role", "option");
        row.appendChild(el("b", null, (it.type === "country" ? "🌍 " : "") + it.label));
        row.appendChild(el("span", null, it.sub));
        row.addEventListener("mousedown", function (e) { e.preventDefault(); pick(it); });
        list.appendChild(row); rows.push({row: row, it: it});
      }
      if (!inp.value.trim()) { list.hidden = true; return; }
      r.hits.forEach(function (h) { add(h, false); });
      if (r.fuzzy.length) { list.appendChild(el("div", "bb-sep", r.hits.length ? "Also close to what you typed:" : "No exact match - did you mean:")); r.fuzzy.forEach(function (h) { add(h, true); }); }
      if (!rows.length) list.appendChild(el("div", "bb-sep", "No match. Try the city, the country or the company name (e.g. 'Madrid', 'Spain', 'Pelichet')."));
      active = rows.length ? 0 : -1; mark(); list.hidden = false;
    }
    function mark() { rows.forEach(function (x, i) { x.row.classList.toggle("on", i === active); }); }
    inp.addEventListener("input", paint);
    inp.addEventListener("focus", function () { if (inp.value.trim()) paint(); });
    inp.addEventListener("blur", function () { setTimeout(function () { list.hidden = true; }, 120); });
    inp.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown" && rows.length) { active = (active + 1) % rows.length; mark(); e.preventDefault(); }
      else if (e.key === "ArrowUp" && rows.length) { active = (active - 1 + rows.length) % rows.length; mark(); e.preventDefault(); }
      else if (e.key === "Enter" && rows[active]) { pick(rows[active].it); e.preventDefault(); }
      else if (e.key === "Escape") { list.hidden = true; }
    });
    if (ctx.cc) {
      bar.appendChild(el("span", "bb-where", "📍 " + ctx.countryName + (ctx.region ? " · " + ctx.region : "")));
      var share = el("button", "bb-btn", "Copy my link"); share.type = "button";
      share.addEventListener("click", function () {
        var u = link();
        (navigator.clipboard ? navigator.clipboard.writeText(u) : Promise.reject()).then(function () { share.textContent = "Copied ✓"; },
          function () { window.prompt("Copy this link", u); });
        setTimeout(function () { share.textContent = "Copy my link"; }, 2000);
      });
      bar.appendChild(share);
      var clear = el("button", "bb-btn ghost", "Show everything"); clear.type = "button";
      clear.addEventListener("click", function () { store("", ""); go({}); });
      bar.appendChild(clear);
    } else {
      bar.appendChild(el("span", "bb-hint", "Type your branch or country: your choice is remembered on every tab."));
    }
    var sug = el("button", "bb-btn ghost", "➕ Suggest a tender or event"); sug.type = "button"; sug.style.marginLeft = "auto";
    var form = el("div", "bb-suggest"); form.hidden = true;
    var ta = el("textarea"); ta.rows = 2; ta.maxLength = 500; ta.placeholder = "Paste a link or describe the tender / event we should follow (platform, country, what you saw)…";
    var send = el("button", "bb-btn", "Send to HQ"); send.type = "button";
    var note = el("span", "bb-hint");
    form.appendChild(ta); form.appendChild(send); form.appendChild(note);
    sug.addEventListener("click", function () { form.hidden = !form.hidden; if (!form.hidden) ta.focus(); });
    send.addEventListener("click", function () {
      if (!ctx.branch) { note.textContent = "Choose your branch first (search box on the left)."; return; }
      if (!ta.value.trim()) return;
      note.textContent = "Sending…";
      fetch("/api/feedback", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({kind: "suggestion", id: "sug-" + Date.now(), title: "Suggestion", branch: ctx.branch, country: ctx.countryName || "", status: "comment", comment: ta.value.trim()})})
        .then(function (r) { note.textContent = r.ok ? "Thanks, sent ✓" : r.status === 503 ? "Shared inbox not switched on yet: please email the suggestion to HQ instead." : "Could not send (" + r.status + ")."; if (r.ok) ta.value = ""; })
        .catch(function () { note.textContent = "Offline: try again later."; });
    });
    bar.appendChild(sug);
    bar.parentNode.insertBefore(form, bar.nextSibling);
  }

  window.BranchCtx = ctx;
  window.BranchLink = link;
  window.BranchTrack = track;
  window.BranchReady = fetch("branch_directory.json", {cache: "no-store"}).then(function (r) { return r.json(); }).then(function (d) {
    resolve(d.countries || {});
    render(d.countries || {});
    confirmBranch();
    if (ctx.confirmed) track("visit:" + location.pathname);
    document.addEventListener("click", function (e) { var a = e.target.closest && e.target.closest(".card a, #tbody a, .ev a"); if (a) track("open_link"); });
    return ctx;
  }).catch(function (e) { console.warn("branch directory unavailable", e); return ctx; });
})();
