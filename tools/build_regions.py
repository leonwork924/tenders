#!/usr/bin/env python3
"""Fill site/regions.json so every country maps to a region button.

Existing entries are kept as they are (hand-edited choices win); every ISO
country that is missing gets a region from the lists below. Run it after
adding a source for a new part of the world:

    python tools/build_regions.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tender_radar.export import CANONICAL_NAMES  # noqa: E402

import pycountry  # noqa: E402

MIDDLE_EAST = {"Bahrain", "Iran", "Iraq", "Israel", "Jordan", "Kuwait", "Lebanon", "Oman",
               "Palestine", "Qatar", "Saudi Arabia", "Syria", "Turkey",
               "United Arab Emirates", "Yemen"}
ASIA = {"Afghanistan", "Armenia", "Azerbaijan", "Bangladesh", "Bhutan", "Brunei", "Cambodia",
        "China", "Georgia", "Hong Kong", "India", "Indonesia", "Japan", "Kazakhstan",
        "Kyrgyzstan", "Laos", "Macao", "Malaysia", "Maldives", "Mongolia", "Myanmar", "Nepal",
        "North Korea", "Pakistan", "Philippines", "Singapore", "South Korea", "Sri Lanka",
        "Taiwan", "Tajikistan", "Thailand", "Timor-Leste", "Turkmenistan", "Uzbekistan",
        "Vietnam"}
OCEANIA = {"Australia", "New Zealand", "Fiji", "Papua New Guinea", "Solomon Islands",
           "Vanuatu", "Samoa", "Tonga", "Kiribati", "Tuvalu", "Palau", "Micronesia, Federated States of",
           "Marshall Islands", "Nauru", "New Caledonia", "French Polynesia"}
AFRICA_NORTH = {"Egypt", "Morocco", "Tunisia", "Algeria", "Libya", "Sudan"}
EUROPE_EXTRA = {"Moldova", "Ukraine", "Belarus", "Russia", "Cyprus", "Iceland", "Liechtenstein",
                "Russian Federation", "Monaco", "San Marino", "Andorra", "Malta", "Montenegro", "North Macedonia",
                "Serbia", "Kosovo", "Switzerland", "Norway", "United Kingdom"}

path = ROOT / "site" / "regions.json"
regions = json.loads(path.read_text(encoding="utf-8"))
added = 0
for c in pycountry.countries:
    name = CANONICAL_NAMES.get(c.name, c.name)
    if name in regions:
        continue
    if name in MIDDLE_EAST:
        r = "Middle East"
    elif name in ASIA:
        r = "Asia"
    elif name in OCEANIA:
        r = "Oceania"
    elif name in AFRICA_NORTH or c.alpha_2 in {"DZ", "EG", "LY", "MA", "TN", "SD"}:
        r = "Africa"
    elif name in EUROPE_EXTRA:
        r = "Europe"
    else:
        continue  # leave the rest to the existing hand-made map
    regions[name] = r
    added += 1
# Australia and New Zealand were filed under "Other sources"; Oceania is clearer.
for n in ("Australia", "New Zealand"):
    regions[n] = "Oceania"
path.write_text(json.dumps(dict(sorted(regions.items())), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8")
print(f"added {added} countries; total {len(regions)}")
