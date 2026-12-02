/* Branch feedback buttons. Any element <div class="fb" data-kind="tender|event" data-id=".." data-title=".."> is
 * turned into: Interested / Not relevant / Already on it / comment. Needs branch.js (window.BranchCtx).
 * The answer is sent to /api/feedback; if the API has no storage yet it is kept on this device only. */
(function () {
  "use strict";
  var LS = "tr_fb";
  var BTN = [["interested", "👍 Interested"], ["not_relevant", "🚫 Not relevant"], ["known", "📌 Already on it"]];
  var OUT = [["applied", "📨 Applied"], ["won", "🏆 Won"], ["lost", "❌ Lost"]];
  var mine = {};
  try { mine = JSON.parse(localStorage.getItem(LS) || "{}"); } catch (e) { mine = {}; }
  var summary = {};
  var summaryReady = fetch("/api/feedback?summary=1", {cache: "no-store"}).then(function (r) { return r.ok ? r.json() : {}; })
    .then(function (d) { summary = d || {}; }).catch(function () { summary = {}; });

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function save() { try { localStorage.setItem(LS, JSON.stringify(mine)); } catch (e) {} }
  function mkey(kind, id) { return (window.BranchCtx && BranchCtx.branch || "") + "|" + kind + "|" + id; }

  function sumText(kind, id) {
    var s = summary[kind + "|" + id];
    if (!s) return "";
    var parts = [];
    if (s.interested && s.interested.length) parts.push("Interested: " + s.interested.slice(0, 4).join(", ") + (s.interested.length > 4 ? " +" + (s.interested.length - 4) : ""));
    ["applied", "won", "lost"].forEach(function (k) { if (s[k] && s[k].length) parts.push(k.charAt(0).toUpperCase() + k.slice(1) + ": " + s[k].slice(0, 4).join(", ")); });
    if (s.known && s.known.length) parts.push("Already on it: " + s.known.slice(0, 4).join(", "));
    if (s.not_relevant) parts.push(s.not_relevant + " not relevant");
    return parts.join(" · ");
  }

  function send(root, status, comment, msg, paint) {
    var ctx = window.BranchCtx || {};
    if (!ctx.branch || !ctx.confirmed) {
      msg.textContent = "Pick and confirm your branch in the bar above first.";
      var s = document.getElementById("branch-search"); if (s) s.focus();
      return;
    }
    var kind = root.dataset.kind, id = root.dataset.id;
    var body = {kind: kind, id: id, title: root.dataset.title || "", branch: ctx.branch, country: ctx.countryName || "", status: status, comment: comment || ""};
    if (status !== "comment") { mine[mkey(kind, id)] = status; save(); paint(); }
    msg.textContent = "Sending…";
    fetch("/api/feedback", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)}).then(function (r) {
      if (r.ok) msg.textContent = "Thanks, sent ✓";
      else if (r.status === 503) msg.textContent = "Saved on this device only (shared feedback not switched on yet).";
      else msg.textContent = "Could not send (" + r.status + "). Try again.";
    }).catch(function () { msg.textContent = "Offline: saved on this device only."; });
  }

  function build(root) {
    if (root.dataset.ready) return;
    root.dataset.ready = "1";
    var kind = root.dataset.kind, id = root.dataset.id;
    var buttons = (kind === "tender" ? BTN.concat(OUT) : BTN).map(function (b) {
      var x = el("button", "", b[1]); x.type = "button"; x.dataset.status = b[0]; return x;
    });
    var cbtn = el("button", "", "💬"); cbtn.type = "button"; cbtn.title = "Add a comment";
    var msg = el("span", "fb-msg"), sum = el("span", "fb-sum", sumText(kind, id));
    var box = el("span"); box.style.display = "none";
    var inp = el("input"); inp.type = "text"; inp.maxLength = 500; inp.placeholder = "Comment for the HQ team…";
    var ok = el("button", "", "Send"); ok.type = "button";
    box.appendChild(inp); box.appendChild(ok);
    function paint() {
      var cur = mine[mkey(kind, id)];
      buttons.forEach(function (b) { b.classList.toggle("on", b.dataset.status === cur); });
    }
    buttons.forEach(function (b) { b.addEventListener("click", function () { send(root, b.dataset.status, "", msg, paint); }); });
    cbtn.addEventListener("click", function () { box.style.display = box.style.display === "none" ? "" : "none"; if (box.style.display === "") inp.focus(); });
    ok.addEventListener("click", function () { if (inp.value.trim()) { send(root, "comment", inp.value.trim(), msg, paint); inp.value = ""; box.style.display = "none"; } });
    buttons.concat([cbtn]).forEach(function (b) { root.appendChild(b); });
    root.appendChild(box); root.appendChild(sum); root.appendChild(msg);
    paint();
  }

  window.Feedback = {
    mount: function (scope) {
      var run = function () { Array.prototype.forEach.call((scope || document).querySelectorAll(".fb[data-id]"), build); };
      var ready = window.BranchReady || Promise.resolve();
      Promise.all([summaryReady, ready]).then(run);
    },
  };
})();
