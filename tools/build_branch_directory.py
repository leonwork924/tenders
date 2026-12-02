"""Build site/branch_directory.json: country -> branches (names only, repo is public).

    python tools/build_branch_directory.py

Source: alerts/branches_by_country.json (Santa Fe / Sanelo already excluded).
Adds the region from site/regions.json so the site can offer "my region" views.
"""
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


REGION_FIX = {"CD": "Africa", "CG": "Africa", "CV": "Africa", "CN": "Asia", "KR": "Asia",
              "GF": "Caribbean / Overseas Territories", "RE": "Caribbean / Overseas Territories",
              "YT": "Caribbean / Overseas Territories", "MX": "Americas", "SK": "Europe"}


def main() -> None:
    src = json.loads((ROOT / "alerts" / "branches_by_country.json").read_text(encoding="utf-8"))["countries"]
    regions = json.loads((ROOT / "site" / "regions.json").read_text(encoding="utf-8"))
    out = {}
    for cc, branches in sorted(src.items()):
        if not branches:
            continue
        name = branches[0].get("country") or cc
        out[cc] = {
            "name": name,
            "region": REGION_FIX.get(cc) or regions.get(name, ""),
            "branches": sorted({b["branch"] for b in branches}, key=str.lower),
        }
    doc = {"generated": date.today().isoformat(), "countries": out}
    (ROOT / "site" / "branch_directory.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"branch_directory.json: {len(out)} countries, {sum(len(v['branches']) for v in out.values())} branches, "
          f"{sum(1 for v in out.values() if not v['region'])} without region")


if __name__ == "__main__":
    main()
