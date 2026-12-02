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

  function store(v) { try { if (v) localStorage.setItem(KEY, v); else localStorage.removeItem(KEY); } catch (e) {} }
  function stored() { try { return localStorage.getItem(KEY) || ""; } catch (e) { return ""; } }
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
    if (hit) { ctx.branch = hit.name; ctx.cc = hit.cc; store(hit.name); }
    else if (c) { ctx.cc = c; }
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

  function render(dir) {
    var bar = document.getElementById("branch-bar");
    if (!bar) {
      bar = el("div"); bar.id = "branch-bar";
      var nav = document.querySelector("nav.site-tabs");
      if (nav && nav.parentNode) nav.parentNode.insertBefore(bar, nav.nextSibling); else document.body.insertBefore(bar, document.body.firstChild);
    }
    bar.className = "branch-bar";
    bar.textContent = "";
    bar.appendChild(el("span", "bb-label", "Your branch"));
    var sel = el("select"); sel.id = "branch-select";
    sel.appendChild(new Option(ctx.cc && !ctx.branch ? "Country view: " + ctx.countryName : "Choose your branch…", ""));
    Object.keys(dir).sort(function (a, b) { return dir[a].name < dir[b].name ? -1 : 1; }).forEach(function (cc) {
      var g = document.createElement("optgroup"); g.label = dir[cc].name;
      dir[cc].branches.forEach(function (n) { var o = new Option(n, cc + "|" + n); if (n === ctx.branch && cc === ctx.cc) o.selected = true; g.appendChild(o); });
      sel.appendChild(g);
    });
    sel.addEventListener("change", function () {
      if (!sel.value) { store(""); go({}); return; }
      var p = sel.value.split("|");
      go({branch: p.slice(1).join("|"), country: p[0]});
    });
    bar.appendChild(sel);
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
      clear.addEventListener("click", function () { store(""); go({}); });
      bar.appendChild(clear);
    } else {
      bar.appendChild(el("span", "bb-hint", "Pick your branch to see the tenders and events for your country and to send feedback."));
    }
  }

  window.BranchCtx = ctx;
  window.BranchLink = link;
  window.BranchReady = fetch("branch_directory.json", {cache: "no-store"}).then(function (r) { return r.json(); }).then(function (d) {
    resolve(d.countries || {});
    render(d.countries || {});
    return ctx;
  }).catch(function (e) { console.warn("branch directory unavailable", e); return ctx; });
})();
