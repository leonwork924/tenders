"""branch_digest.py -- digest hebdomadaire PAR PAYS (tenders actifs + salons) -> alerts/data/outbox.json.

Lit site/data.json, site/events.json et site/branch_directory.json (noms de branches seulement, repo public).
Un e-mail par pays qui a au moins un tender actif au-dessus du seuil ou un salon a venir. Rien n'est envoye ici :
tools/create_tender_drafts.ps1 fabrique des brouillons Outlook, a relire et envoyer a la main.
MODE TEST (alerts/config.json mode=test) : tout va a Leon seul, les branches visees sont listees dans le corps.
Cadence : au plus un digest tous les 6 jours (alerts/data/digest_state.json), sauf --force.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = HERE / "data"
SITE = "https://tenders-rho.vercel.app"
MIN_SCORE = 15.0
MAX_TENDERS = 8
MAX_EVENTS = 3
EVENT_HORIZON_DAYS = 365
EXCLUDED = ("santa fe", "sanelo")


def load(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def build(cc: str, info: dict, tenders: list, events: list, test_mode: bool, today: date) -> dict:
    name = info.get("name", cc)
    branches = [b for b in info.get("branches", []) if not any(x in b.lower() for x in EXCLUDED)]
    link = f"{SITE}/?country={cc}"
    new_n = sum(1 for t in tenders if t.get("is_new"))
    L = [f"Tender Radar - weekly summary for {name}", "",
         f"{len(tenders)} open tender(s) matching relocation / moving / archiving / digitisation"
         + (f", {new_n} new this week." if new_n else "."), ""]
    for t in tenders[:MAX_TENDERS]:
        dl = f" | deadline {t['deadline']}" if t.get("deadline") else ""
        val = f" | {t['value']:,.0f} {t.get('currency') or ''}".rstrip() if t.get("value") else ""
        star = "NEW " if t.get("is_new") else ""
        L += [f"- {star}[{t['score']:.0f}] {t['title'][:110]}{dl}{val}", f"    Buyer: {t.get('buyer') or 'n/a'}", f"    {t['url']}"]
    if len(tenders) > MAX_TENDERS:
        L.append(f"  ... and {len(tenders) - MAX_TENDERS} more on the site.")
    if events:
        L += ["", "Upcoming events worth a visit:"]
        for e in events[:MAX_EVENTS]:
            L.append(f"- {e['start']} {e['name']} ({e.get('city') or ''}, {e.get('country_name') or ''}) {e.get('url') or ''}")
    L += ["", f"All tenders for {name}, with a feedback button (Interested / Not relevant / Already known): {link}",
          "Your feedback tunes the scoring - 10 seconds per tender is enough.", ""]
    if test_mode:
        L += ["TEST MODE: this summary goes to Leon only.",
              "Would be sent to: " + ("; ".join(branches) if branches else "(no branch listed - handle centrally)"), ""]
    L.append("Automatic message from Tender Radar: please check each notice before acting.")
    wk = today.isocalendar()
    return {"id": f"BRANCH-DIGEST:{cc}:{wk[0]}-W{wk[1]:02d}",
            "subject": f"[Tender Radar] {name}: {len(tenders)} open tender(s)" + (f", {new_n} new" if new_n else "") + f" - week {wk[1]}",
            "body": "\n".join(L),
            "meta": {"name": f"Branch digest {cc} {wk[0]}-W{wk[1]:02d}", "event": "branch-digest", "location": name,
                     "branch": "; ".join(branches[:5]), "link": link}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--force", action="store_true", help="ignore la cadence de 6 jours")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--min-score", type=float, default=MIN_SCORE)
    a = ap.parse_args(argv)
    today = date.today()
    cfg = load(HERE / "config.json", {})
    test_mode = cfg.get("mode", "test") == "test"
    state_p, outbox_p = DATA / "digest_state.json", DATA / "outbox.json"
    state = load(state_p, {})
    if not a.force and state.get("last"):
        if (today - date.fromisoformat(state["last"])).days < 6:
            print(f"Dernier digest {state['last']} : trop tot (cadence 6 jours).")
            return 0
    data = load(ROOT / "site" / "data.json", {})
    directory = load(ROOT / "site" / "branch_directory.json", {}).get("countries", {})
    events = load(ROOT / "site" / "events.json", {}).get("events", [])
    by_cc: dict[str, list] = {}
    for t in data.get("items", []):
        if t.get("cc") and t.get("score", 0) >= a.min_score and (not t.get("deadline") or t["deadline"] >= today.isoformat()):
            by_cc.setdefault(t["cc"], []).append(t)
    horizon = (today + timedelta(days=EVENT_HORIZON_DAYS)).isoformat()
    ev_cc: dict[str, list] = {}
    for e in events:
        if e.get("country") and today.isoformat() <= e.get("start", "") <= horizon:
            ev_cc.setdefault(e["country"], []).append(e)
    mails = []
    for cc in sorted(set(by_cc) | set(ev_cc)):
        if cc not in directory:
            continue
        ts = sorted(by_cc.get(cc, []), key=lambda t: (not t.get("is_new"), -t["score"]))
        if not ts:  # pays avec salon seulement : pas de mail hebdo (trop de bruit)
            continue
        mails.append(build(cc, directory[cc], ts, sorted(ev_cc.get(cc, []), key=lambda e: e["start"]), test_mode, today))
    print(f"{len(mails)} digest(s) pays.")
    for m in mails[:3]:
        print("=" * 70, f"\nSUBJECT: {m['subject']}\n" + "-" * 70 + f"\n{m['body']}\n")
    if a.dry_run:
        print("[dry-run] rien ecrit.")
        return 0
    outbox = load(outbox_p, [])
    have = {o["id"] for o in outbox}
    for m in mails:
        if m["id"] not in have:
            outbox.append({"id": m["id"], "created": today.isoformat(), "to": [], "subject": m["subject"], "body": m["body"], "meta": m["meta"]})
    outbox_p.parent.mkdir(parents=True, exist_ok=True)
    outbox_p.write_text(json.dumps(outbox, ensure_ascii=False, indent=1), encoding="utf-8")
    state_p.write_text(json.dumps({"last": today.isoformat(), "count": len(mails)}), encoding="utf-8")
    print(f"{len(mails)} e-mail(s) mis en file (aucun envoi).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
