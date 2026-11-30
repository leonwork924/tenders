"""Rule-based tender brief: what is asked, what to prepare, which service line.

No LLM and no network: it reads the title / description / score explanation we
already store and flags requirements through multilingual patterns. It only
reports what the stored text actually says; empty fields mean "not stated in
the text we hold" (descriptions are capped), so the notice link stays the source.
"""
from __future__ import annotations

import re

SERVICE_LINES = {
    "records_management": "Archiving / records management",
    "digitisation": "Digitisation / scanning",
    "av_media": "AV / media archives",
    "heritage": "Heritage / museum logistics",
    "mobility": "Relocation / removals",
    "fine_art": "Fine art handling & transport",
    "hospitality": "Hospitality / temporary housing",
    "support": "Support services",
}

# (label, regex) - flags only when the text states it
REQUIREMENT_PATTERNS = [
    ("ISO 27001 / information security", r"iso\s*/?\s*(iec\s*)?27001|information security|sécurité de l'information|informationssicherheit"),
    ("ISO 9001 quality", r"iso\s*9001"),
    ("ISO 14001 / environmental", r"iso\s*14001|environmental management"),
    ("ISO 15489 / records standards", r"iso\s*15489|iso\s*16175|moreq|iso\s*9706"),
    ("Security clearance / vetting", r"security clearance|habilitation|vetting|nato secret|confidential clearance|sicherheitsüberprüfung|nulla osta"),
    ("Local presence / registered entity", r"local (office|presence|entity|company|representation)|registered (office|in)|établi(e)? (en|au|à)|présence locale|sede (legale|locale)|domicilio|vestiging in|siedziba"),
    ("Bid / performance guarantee", r"bid (bond|security|guarantee|deposit)|tender (security|guarantee|bond)|performance (bond|guarantee|security)|garantie (de soumission|bancaire|de bonne exécution)|caution|bietergarantie|wadium|garanzia provvisoria|fianza|garantía (provisional|definitiva)"),
    ("Site visit / briefing", r"site visit|pre-?bid (meeting|conference)|briefing session|visite (sur )?site|visita (técnica|obligatoria|sopralluogo)|sopralluogo|ortsbesichtigung|wizja lokalna"),
    ("Minimum turnover / financial standing", r"(minimum|annual|average) (annual )?turnover|chiffre d'affaires|volumen de negocios|fatturato|jahresumsatz|obrót"),
    ("References / years of experience", r"\b\d{1,2}\s*(\+\s*)?years?'? (of )?(relevant )?experience|similar (contracts|projects|assignments)|références? (similaires|de contrats)|experiencia (mínima|previa|similar)|esperienza (analoga|pregressa)|referenzen|doświadczenie"),
    ("Insurance cover", r"(professional indemnity|public liability|goods in transit|all[- ]risk) insurance|assurance (responsabilité|rc)|seguro de responsabilidad|polizza"),
    ("Consortium / subcontracting rules", r"consorti(um|a)|joint venture|subcontract|sous-traitance|groupement|subcontrat|raggruppamento|bietergemeinschaft|podwykonaw"),
    ("Local language / on-site staff", r"(arabic|french|english|spanish|portuguese)[- ]speaking|local staff|personnel (local|sur place)|nationals"),
    ("Secure / climate-controlled storage", r"climate[- ]controlled|secure (storage|facility|premises)|fire[- ]proof|ignifug|temperature and humidity|entrepôt sécurisé|almacén seguro"),
    ("Framework / multi-year contract", r"framework agreement|accord[- ]cadre|acuerdo marco|accordo quadro|rahmenvertrag|umowa ramowa|\b\d{1,2}\s*(years|ans|años|anni|jahre)\b"),
    ("Split into lots", r"\b(lots?|lotes|lotti|lose|części)\b\s*(\d|:|no\.)|divided into lots|alloti"),
    ("Electronic submission only", r"electronic(ally)? (submission|tender)|e-?submission|dépôt (électronique|dématérialisé)|presentación electrónica|offerta telematica"),
]

_COMPILED = [(lab, re.compile(rx, re.I)) for lab, rx in REQUIREMENT_PATTERNS]
_GROUP = re.compile(r"(?:^|\|\s*)([a-z_]+)\((\d+(?:\.\d+)?)\)")


def service_lines(matched: str) -> list[str]:
    out = []
    for name, w in _GROUP.findall(matched or ""):
        if name in SERVICE_LINES and name != "support" and float(w) >= 4:
            out.append(SERVICE_LINES[name])
    return out


def requirements(text: str) -> list[str]:
    return [lab for lab, rx in _COMPILED if rx.search(text or "")]


def build_brief(d: dict, has_branch: bool | None = None) -> dict:
    """d: tender dict with title/description/matched/deadline/value/currency/country_name."""
    text = " ".join(str(d.get(k) or "") for k in ("title", "description"))
    reqs = requirements(text)
    lines = service_lines(d.get("matched") or "")
    parts = []
    if lines:
        parts.append("Scope: " + ", ".join(lines))
    if d.get("value"):
        try:
            parts.append(f"Value: {float(d['value']):,.0f} {d.get('currency') or ''}".strip())
        except (TypeError, ValueError):
            pass
    if d.get("deadline"):
        parts.append(f"Deadline: {str(d['deadline'])[:10]}")
    return {
        "lines": lines,
        "requirements": reqs,
        "headline": " | ".join(parts),
        "branch": has_branch,
    }
