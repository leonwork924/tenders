from __future__ import annotations

import logging
import re
from datetime import date, timedelta

from ..models import Tender
from ..active import has_future_deadline
from ..normalize import clean_html, parse_date, parse_value
from .base import Source, SourceError

log = logging.getLogger(__name__)


def _pick(row, *names):
    for name in names:
        v = row.get(name) if isinstance(row, dict) else None
        if v not in (None, "", []):
            return v
    return ""


def _text(v):
    if isinstance(v, dict):
        return " ".join(_text(x) for x in v.values())
    if isinstance(v, list):
        return " ".join(_text(x) for x in v)
    return str(v or "")


def build_where(since, keyword_query: str) -> str:
    """ODS v2.0 `where` clause: date window + keyword search on the object text.

    The old code passed ``q=...``; the v2.0 records endpoint ignores ``q``
    (verified 2026-11-30: results and total were identical with and without it),
    so the keywords never filtered anything. ``search(field,"term")`` does.
    """
    where = f'dateparution >= "{since.isoformat()}"'
    terms = [t.strip().strip('"').replace('"', "") for t in re.split(r"\s+OR\s+", keyword_query or "", flags=re.I)]
    terms = [t for t in terms if t]
    if terms:
        where += " AND (" + " OR ".join(f'search(objet,"{t}")' for t in terms) + ")"
    return where


class BoampSource(Source):
    """Official French BOAMP OpenDataSoft API; no API key required."""

    def fetch(self) -> list[Tender]:
        base = self.settings.get(
            "base_url",
            "https://boamp-datadila.opendatasoft.com/api/explore/v2.0/catalog/datasets/boamp/records",
        )
        limit = min(int(self.settings.get("page_size", 100)), 100)
        max_pages = int(self.settings.get("max_pages", 10))
        keyword = (self.settings.get("query") or "").strip()
        natures = {n.lower() for n in self.settings.get("natures", ["Avis de marché"])}
        since = self.since()
        tenders: list[Tender] = []
        raw_rows = 0

        for page in range(max_pages):
            # Without order_by the API returns the OLDEST records first (2015...),
            # so the first 1000 rows were all outside the lookback window and the
            # source reported "ok" with 0 rows forever. Sort newest-first and let
            # the server filter on dateparution.
            params = {"limit": limit, "offset": page * limit,
                      "order_by": "dateparution desc",
                      "where": build_where(since, keyword)}
            data = self.get(base, params=params).json()
            rows = data.get("results") or data.get("records") or []
            if not isinstance(rows, list):
                raise SourceError("boamp: unexpected API response")
            raw_rows += len(rows)

            for item in rows:
                row = item.get("record", {}).get("fields", item) if isinstance(item, dict) else {}
                nature = _text(_pick(row, "nature_libelle", "nature")).strip().lower()
                if natures and nature and nature not in natures:
                    continue
                title = clean_html(_text(_pick(row, "objet", "objet_marche", "titre", "title", "description")))
                ref = _text(_pick(row, "idweb", "id", "reference", "numero_avis", "numero"))
                if not title or not ref:
                    continue
                published = parse_date(_pick(row, "dateparution", "date_publication", "publication_date", "date"))
                if published and published < since:
                    continue
                deadline = parse_date(_pick(row, "datelimitereponse", "date_limite_reponse", "deadline", "date_limite"))
                buyer = clean_html(_text(_pick(row, "nomacheteur", "organisme", "nom_organisme", "acheteur", "buyer")))
                description = clean_html(_text(_pick(row, "description", "descriptif", "texte", "objet")))[:8000]
                cpv = _text(_pick(row, "cpv", "code_cpv", "classification_cpv"))
                value = parse_value(_pick(row, "montant", "valeur", "estimated_value", "montant_ht"))
                url = _text(_pick(row, "url_avis", "url", "url_notice", "lien"))
                if not url and ref:
                    url = f"https://www.boamp.fr/pages/avis/?q=idweb:{ref}"
                tenders.append(Tender(
                    source=self.name, source_id=ref, title=title, url=url,
                    buyer=buyer, country="FR", description=description, cpv=cpv,
                    published=published, deadline=deadline, value=value, currency="EUR",
                    raw_ref=ref,
                ))
            log.info("BOAMP page %s: %s records", page + 1, len(rows))
            if len(rows) < limit:
                break
        log.info("BOAMP: %s raw rows received, %s kept (since %s)", raw_rows, len(tenders), since)
        if raw_rows and not tenders:
            raise SourceError(
                f"boamp: API returned {raw_rows} rows but none kept (nature/date filter); "
                "check ordering and field names")
        return tenders
