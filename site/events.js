(function () {
  "use strict";
  var LABEL = {moving: "Moving", relocation: "Relocation & mobility", archiving: "Archiving & records", digitisation: "Digitisation"};
  var ROLE = {exhibit: "Exhibit", attend: "Visit", network: "Network"};
  var STATUS = {official: "Dates confirmed", check: "Dates to confirm", tbc: "Dates not announced"};
  var MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"];
  var data = [], ctx = {}, regionOfCc = {};

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function fmt(iso) {
    var d = new Date(iso + "T00:00:00");
    return d.getDate() + " " + MONTHS[d.getMonth()].slice(0, 3);
  }
  function range(ev) {
    if (!ev.start) return ["TBC", ""];
    var y = ev.start.slice(0, 4);
    if (ev.end && ev.end !== ev.start) return [fmt(ev.start) + " – " + fmt(ev.end), y];
    return [fmt(ev.start), y];
  }
  function flag(cc) {
    if (!cc || cc.length !== 2) return "";
    return String.fromCodePoint.apply(null, cc.toUpperCase().split("").map(function (c) { return 127397 + c.charCodeAt(0); })) + " ";
  }
  function safeUrl(u) { return /^https?:\/\//i.test(u || "") ? u : ""; }

  function downloadIcs(e) {
    function d(iso) { return iso.replace(/-/g, ""); }
    function plus1(iso) { var x = new Date(iso + "T00:00:00Z"); x.setUTCDate(x.getUTCDate() + 1); return x.toISOString().slice(0, 10); }
    function esc(t) { return String(t || "").replace(/([,;\\])/g, "\\$1").replace(/\n/g, "\\n"); }
    var lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Tender Radar//EN", "BEGIN:VEVENT",
      "UID:" + d(e.start) + "-" + encodeURIComponent(e.name).slice(0, 40) + "@tender-radar",
      "DTSTAMP:" + new Date().toISOString().replace(/[-:]/g, "").slice(0, 15) + "Z",
      "DTSTART;VALUE=DATE:" + d(e.start), "DTEND;VALUE=DATE:" + d(plus1(e.end || e.start)),
      "SUMMARY:" + esc(e.name), "LOCATION:" + esc([e.city, e.country_name].filter(Boolean).join(", ")),
      "DESCRIPTION:" + esc((e.note || "") + (e.url ? " " + e.url : "")), "END:VEVENT", "END:VCALENDAR"];
    var blob = new Blob([lines.join("\r\n")], {type: "text/calendar"});
    var a = document.createElement("a"); a.href = URL.createObjectURL(blob);
    a.download = e.name.replace(/[^a-z0-9]+/gi, "-").slice(0, 40) + ".ics"; document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }

  function render() {
    var q = document.getElementById("q").value.trim().toLowerCase();
    var th = document.getElementById("theme").value;
    var ro = document.getElementById("role").value;
    var st = document.getElementById("status").value;
    var co = document.getElementById("country").value;
    var sc = document.getElementById("view-scope").value;
    var list = document.getElementById("list");
    list.textContent = "";
    var shown = data.filter(function (e) {
      if (th && e.themes.indexOf(th) < 0) return false;
      if (ro && e.role.indexOf(ro) < 0) return false;
      if (st && e.status !== st) return false;
      if (co && e.country !== co) return false;
      if (ctx.cc && sc === "country" && e.country && e.country !== ctx.cc) return false;
      if (ctx.cc && sc === "region" && e.country && regionOfCc[e.country] !== ctx.region) return false;
      if (q && (e.name + " " + e.city + " " + e.organizer + " " + e.country_name).toLowerCase().indexOf(q) < 0) return false;
      return true;
    });
    if (!shown.length) { list.appendChild(el("p", "ev-meta", "No event matches these filters.")); return; }
    var current = null;
    shown.forEach(function (e) {
      var key = e.start ? MONTHS[new Date(e.start + "T00:00:00").getMonth()] + " " + e.start.slice(0, 4) : "Dates not announced yet";
      if (key !== current) { list.appendChild(el("div", "ev-month", key)); current = key; }
      var card = el("div", "ev");
      var r = range(e);
      var d = el("div", "ev-date", r[0]); d.appendChild(el("small", "", r[1]));
      card.appendChild(d);
      var body = el("div");
      var h = el("h3"), url = safeUrl(e.url);
      if (url) { var a = el("a", "", e.name); a.href = url; a.target = "_blank"; a.rel = "noopener"; h.appendChild(a); }
      else h.textContent = e.name;
      body.appendChild(h);
      var loc = el("div", "ev-loc");
      if (e.city || e.country) {
        loc.textContent = "📍 " + flag(e.country) + [e.city, e.country_name].filter(Boolean).join(", ");
      } else { loc.textContent = "📍 Location to be announced"; loc.className += " tbc"; }
      body.appendChild(loc);
      body.appendChild(el("div", "ev-meta", e.organizer));
      if (e.start && e.status !== "tbc") {
        var cal = el("a", "ev-cal", "📆 Add to calendar"); cal.href = "#";
        cal.addEventListener("click", function (ev) { ev.preventDefault(); downloadIcs(e); });
        body.appendChild(cal);
      }
      var chips = el("div");
      chips.appendChild(el("span", "chip " + e.status, STATUS[e.status]));
      e.themes.forEach(function (t) { chips.appendChild(el("span", "chip", LABEL[t] || t)); });
      e.role.forEach(function (t) { chips.appendChild(el("span", "chip", ROLE[t] || t)); });
      body.appendChild(chips);
      if (e.note) body.appendChild(el("div", "ev-note", e.note));
      if (e.branches && e.branches.length) {
        var b = e.branches.slice(0, 6).join(", ") + (e.branches.length > 6 ? " +" + (e.branches.length - 6) : "");
        body.appendChild(el("div", "ev-br", "Branches in " + e.country + ": " + b));
      }
      var fb = el("div", "fb");
      fb.dataset.kind = "event"; fb.dataset.id = e.name + "|" + (e.start || "tbc"); fb.dataset.title = e.name;
      body.appendChild(fb);
      card.appendChild(body);
      list.appendChild(card);
    });
    if (window.Feedback) Feedback.mount(list);
  }

  var ready = window.BranchReady || Promise.resolve({});
  Promise.all([fetch("events.json?" + Date.now()).then(function (r) { return r.json(); }), ready]).then(function (res) {
    var d = res[0]; ctx = res[1] || {};
    data = d.events || [];
    var dir = ctx.dir || {};
    Object.keys(dir).forEach(function (cc) { regionOfCc[cc] = dir[cc].region; });
    var scopeSel = document.getElementById("view-scope");
    if (ctx.cc) {
      var opts = [["country", "My country (" + ctx.countryName + ")"]];
      if (ctx.region) opts.push(["region", "My region (" + ctx.region + ")"]);
      opts.push(["all", "Everything"]);
      opts.forEach(function (o) { scopeSel.appendChild(new Option(o[1], o[0])); });
      scopeSel.value = ctx.region ? "region" : "all";
      scopeSel.addEventListener("input", render);
    } else { scopeSel.style.display = "none"; document.getElementById("view-scope-label").style.display = "none"; }
    var sel = document.getElementById("country"), seen = {};
    data.forEach(function (e) { if (e.country && !seen[e.country]) seen[e.country] = e.country_name; });
    Object.keys(seen).sort(function (a, b) { return seen[a] < seen[b] ? -1 : 1; }).forEach(function (cc) {
      var o = document.createElement("option"); o.value = cc; o.textContent = flag(cc) + seen[cc]; sel.appendChild(o);
    });
    document.getElementById("generated").textContent = d.generated;
    document.getElementById("count").textContent = d.count;
    render();
  }).catch(function (err) {
    document.getElementById("list").textContent = "Could not load events.json (" + err + ")";
  });
  ["q", "theme", "role", "status", "country"].forEach(function (id) {
    document.getElementById(id).addEventListener("input", render);
  });
})();
