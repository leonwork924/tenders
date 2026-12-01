(function () {
  "use strict";
  var LABEL = {moving: "Moving", relocation: "Relocation & mobility", archiving: "Archiving & records", digitisation: "Digitisation"};
  var ROLE = {exhibit: "Exhibit", attend: "Visit", network: "Network"};
  var STATUS = {official: "Dates confirmed", check: "Dates to confirm", tbc: "Dates not announced"};
  var MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"];
  var data = [];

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
  function safeUrl(u) { return /^https?:\/\//i.test(u || "") ? u : ""; }

  function render() {
    var q = document.getElementById("q").value.trim().toLowerCase();
    var th = document.getElementById("theme").value;
    var ro = document.getElementById("role").value;
    var st = document.getElementById("status").value;
    var list = document.getElementById("list");
    list.textContent = "";
    var shown = data.filter(function (e) {
      if (th && e.themes.indexOf(th) < 0) return false;
      if (ro && e.role.indexOf(ro) < 0) return false;
      if (st && e.status !== st) return false;
      if (q && (e.name + " " + e.city + " " + e.organizer + " " + e.country).toLowerCase().indexOf(q) < 0) return false;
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
      var where = [e.city, e.country].filter(Boolean).join(", ");
      body.appendChild(el("div", "ev-meta", [where || "Location to be confirmed", e.organizer].join(" · ")));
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
      card.appendChild(body);
      list.appendChild(card);
    });
  }

  fetch("events.json?" + Date.now()).then(function (r) { return r.json(); }).then(function (d) {
    data = d.events || [];
    document.getElementById("generated").textContent = d.generated;
    document.getElementById("count").textContent = d.count;
    render();
  }).catch(function (err) {
    document.getElementById("list").textContent = "Could not load events.json (" + err + ")";
  });
  ["q", "theme", "role", "status"].forEach(function (id) {
    document.getElementById(id).addEventListener("input", render);
  });
})();
