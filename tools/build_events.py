"""Build site/events.json from events/events_manual.yaml.

    python tools/build_events.py

Drops events that ended more than 7 days ago, sorts by date (TBC last) and
attaches the branches of the event's country (names only: the repo is public).
"""
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
THEMES = {"relocation", "moving", "archiving", "digitisation"}
STATUS = {"official", "check", "tbc"}
COUNTRY = {"AR": "Argentina", "AU": "Australia", "FR": "France", "GB": "United Kingdom", "MX": "Mexico",
           "MY": "Malaysia", "US": "United States", "ES": "Spain", "DE": "Germany", "IT": "Italy",
           "NL": "Netherlands", "BE": "Belgium", "CH": "Switzerland", "AE": "United Arab Emirates",
           "SG": "Singapore", "HK": "Hong Kong", "CN": "China", "JP": "Japan", "ZA": "South Africa",
           "CA": "Canada", "BR": "Brazil", "IN": "India", "SA": "Saudi Arabia", "QA": "Qatar"}


def parse(v):
    if not v:
        return None
    if isinstance(v, date):
        return v
    return datetime.strptime(str(v), "%Y-%m-%d").date()


def main() -> None:
    raw = yaml.safe_load((ROOT / "events" / "events_manual.yaml").read_text(encoding="utf-8"))
    branches = json.loads((ROOT / "alerts" / "branches_by_country.json").read_text(encoding="utf-8"))["countries"]
    today = date.today()
    out = []
    for e in raw["events"]:
        start, end = parse(e.get("start")), parse(e.get("end")) or parse(e.get("start"))
        assert e.get("status") in STATUS, e["name"]
        assert set(e.get("themes", [])) <= THEMES, e["name"]
        if end and end < today - timedelta(days=7):
            continue
        cc = e.get("country") or ""
        out.append({
            "name": e["name"], "start": start.isoformat() if start else "",
            "end": end.isoformat() if end else "", "city": e.get("city") or "",
            "country": cc, "country_name": COUNTRY.get(cc, cc), "themes": e.get("themes", []), "role": e.get("role", []),
            "organizer": e.get("organizer", ""), "url": e.get("url", ""),
            "status": e["status"], "note": e.get("note", ""), "checked": str(e.get("checked", "")),
            "branches": [b["branch"] for b in branches.get(cc, [])] if cc else [],
            "days_to": (start - today).days if start else None,
        })
    out.sort(key=lambda x: (x["start"] == "", x["start"], x["name"]))
    doc = {"generated": today.isoformat(), "count": len(out), "events": out}
    (ROOT / "site" / "events.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"events.json: {len(out)} events")


if __name__ == "__main__":
    sys.exit(main())
