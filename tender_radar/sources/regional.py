"""Local/national portals for the Middle East and Europe (no API key needed).

* EtimadSource    - Saudi Arabia (tenders.etimad.sa, visitor JSON endpoint)
* TenderNedSource - Netherlands (TenderNed public API)
* PolandBzpSource - Poland (e-Zamowienia / BZP notice API)
"""
from __future__ import annotations

import time

import logging
from datetime import date, datetime, timedelta

from ..models import Tender
from ..normalize import parse_date
from .base import Source

log = logging.getLogger(__name__)


def _d(value):
    return parse_date(str(value)[:10]) if value else None


class EtimadSource(Source):
    """Saudi Etimad. The visitor endpoint returns 24 rows per page, newest first.
    PublishDateId=5 restricts the list to recent publications, so paging stays short."""

    URL = "https://tenders.etimad.sa/Tender/AllSupplierTendersForVisitorAsync"
    DETAIL = "https://tenders.etimad.sa/Tender/DetailsForVisitor?STenderId={sid}"

    def fetch(self) -> list[Tender]:
        pages = int(self.settings.get("pages", 20))
        publish_id = self.settings.get("publish_date_id", 5)
        out: list[Tender] = []
        seen: set[str] = set()
        self.session.headers.update({
            "X-Requested-With": "XMLHttpRequest", "Accept": "application/json, text/javascript, */*; q=0.01",
            "Referer": "https://tenders.etimad.sa/Tender/AllTendersForVisitor",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9,ar;q=0.8"})
        try:  # prime session cookies like a browser visit
            self.get("https://tenders.etimad.sa/Tender/AllTendersForVisitor")
        except Exception as exc:  # noqa: BLE001
            log.info("Etimad: cookie priming failed (%s), continuing", exc)
        for page in range(1, pages + 1):
            if page > 1:
                time.sleep(float(self.settings.get("page_delay", 3)))
            resp = self.get(self.URL, params={
                "PageNumber": page, "PageSize": 24, "IsSearch": "false",
                "PublishDateId": publish_id})
            try:
                data = resp.json()
            except ValueError:
                from .base import SourceError
                raise SourceError(
                    f"etimad: non-JSON answer (HTTP {resp.status_code}, {resp.headers.get('content-type')}): "
                    f"{resp.text[:80]!r} - the portal may block datacenter IPs") from None
            rows = data.get("data") or []
            if not rows:
                break
            for r in rows:
                tid = str(r.get("tenderId") or "")
                if not tid or tid in seen:
                    continue
                seen.add(tid)
                t = self.parse_row(r)
                if t:
                    out.append(t)
            if page * 24 >= int(data.get("totalCount") or 0):
                break
        log.info("Etimad: %s notices", len(out))
        return out

    def parse_row(self, r: dict):
        title = (r.get("tenderName") or "").strip()
        if not title:
            return None
        sid = r.get("tenderIdString") or ""
        desc = " | ".join(x for x in [r.get("tenderTypeName"), r.get("tenderActivityName"),
                                       r.get("branchName")] if x)
        return Tender(
            source=self.name, source_id=str(r["tenderId"]), title=title,
            url=self.DETAIL.format(sid=sid) if sid else "https://tenders.etimad.sa/Tender/AllTendersForVisitor",
            buyer=(r.get("agencyName") or "").strip(), country="SA", description=desc,
            published=_d(r.get("submitionDate") or r.get("createdAt")),
            deadline=_d(r.get("lastOfferPresentationDate")),
            currency="SAR", language="ar", raw_ref=str(r.get("referenceNumber") or ""),
        )


class TenderNedSource(Source):
    """TenderNed (NL). Newest first; keep contract notices (AAO) only."""

    URL = "https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties"

    def fetch(self) -> list[Tender]:
        pages = int(self.settings.get("pages", 10))
        size = int(self.settings.get("page_size", 100))
        types = set(self.settings.get("types", ["AAO"]))
        cutoff = self.since()
        out: list[Tender] = []
        for page in range(pages):
            data = self.get(self.URL, params={"page": page, "size": size}).json()
            rows = data.get("content") or []
            if not rows:
                break
            old = 0
            for r in rows:
                t = self.parse_row(r, types)
                if t and t.published and t.published < cutoff:
                    old += 1
                elif t:
                    out.append(t)
            if old == len(rows):
                break
        log.info("TenderNed: %s notices", len(out))
        return out

    def parse_row(self, r: dict, types: set):
        if types and (r.get("typePublicatie") or {}).get("code") not in types:
            return None
        title = (r.get("aanbestedingNaam") or "").strip()
        pid = r.get("publicatieId")
        if not title or not pid:
            return None
        href = (r.get("link") or {}).get("href") or f"https://www.tenderned.nl/aankondigingen/overzicht/{pid}"
        return Tender(
            source=self.name, source_id=str(pid), title=title, url=href,
            buyer=(r.get("opdrachtgeverNaam") or "").strip(), country="NL",
            description=(r.get("opdrachtBeschrijving") or "")[:1500],
            published=_d(r.get("publicatieDatum")), deadline=_d(r.get("sluitingsDatum")),
            currency="EUR", language="nl", raw_ref=str(r.get("kenmerk") or ""),
        )


class PolandBzpSource(Source):
    """Poland e-Zamowienia BZP contract notices, fetched in day windows."""

    URL = "https://ezamowienia.gov.pl/mo-board/api/v1/notice"
    DETAIL = "https://ezamowienia.gov.pl/mp-client/search/list/{tid}"

    def fetch(self) -> list[Tender]:
        size = int(self.settings.get("page_size", 500))
        max_pages = int(self.settings.get("max_pages", 6))
        out: dict[str, Tender] = {}
        day = self.since()
        while day <= date.today():
            for page in range(1, max_pages + 1):
                params = {"NoticeType": "ContractNotice", "PageSize": size, "PageNumber": page,
                          "PublicationDateFrom": f"{day}T00:00:00",
                          "PublicationDateTo": f"{day}T23:59:59"}
                rows = self.get(self.URL, params=params).json()
                if not isinstance(rows, list) or not rows:
                    break
                for r in rows:
                    t = self.parse_row(r)
                    if t:
                        out[t.source_id] = t
                if len(rows) < size:
                    break
            day += timedelta(days=1)
        log.info("Poland BZP: %s notices", len(out))
        return list(out.values())

    def parse_row(self, r: dict):
        tid = r.get("tenderId") or r.get("bzpNumber")
        title = (r.get("orderObject") or "").strip()
        if not tid or not title:
            return None
        return Tender(
            source=self.name, source_id=str(r.get("bzpNumber") or tid), title=title,
            url=self.DETAIL.format(tid=tid) if r.get("tenderId") else "https://ezamowienia.gov.pl/pl/",
            buyer=(r.get("organizationName") or "").strip(), country=r.get("organizationCountry") or "PL",
            description=" | ".join(x for x in [r.get("cpvCode"), r.get("organizationCity")] if x),
            cpv=(r.get("cpvCode") or "").split(" ")[0].split("-")[0],
            published=_d(r.get("publicationDate")), deadline=_d(r.get("submittingOffersDate")),
            currency="PLN", language="pl", raw_ref=str(r.get("bzpNumber") or ""),
        )


class CanadaBuysSource(Source):
    """CanadaBuys open tender notices (daily CSV, open notices only)."""

    URL = "https://canadabuys.canada.ca/opendata/pub/openTenderNotice-ouvertAvisAppelOffres.csv"

    def fetch(self) -> list[Tender]:
        import csv
        import io
        raw = self.get(self.settings.get("url", self.URL)).content.decode("utf-8-sig", "replace")
        out = []
        for row in csv.DictReader(io.StringIO(raw)):
            t = self.parse_row(row)
            if t:
                out.append(t)
        log.info("CanadaBuys: %s notices", len(out))
        return out

    def parse_row(self, r: dict):
        if (r.get("tenderStatus-appelOffresStatut-eng") or "Open").strip().lower() != "open":
            return None
        title = (r.get("title-titre-eng") or r.get("title-titre-fra") or "").strip()
        ref = (r.get("referenceNumber-numeroReference") or "").strip()
        if not title or not ref:
            return None
        amend = (r.get("amendmentNumber-numeroModification") or "0").strip()
        desc = (r.get("tenderDescription-descriptionAppelOffres-eng") or "")[:8000]
        return Tender(
            source=self.name, source_id=ref, title=title,
            url=r.get("noticeURL-URLavis-eng") or "https://canadabuys.canada.ca/en/tender-opportunities",
            buyer=(r.get("contractingEntityName-nomEntitContractante-eng") or "").strip(),
            country="CA", description=desc,
            cpv=(r.get("unspsc") or "").strip(),
            published=_d(r.get("publicationDate-datePublication")),
            deadline=_d(r.get("tenderClosingDate-appelOffresDateCloture")),
            currency="CAD", language="en", raw_ref=(r.get("solicitationNumber-numeroSollicitation") or ref) + (f" (amend. {amend})" if amend not in ("", "0", "000") else ""),
        )


class PncpBrazilSource(Source):
    """Brazil PNCP: contracting processes still open for proposals."""

    URL = "https://pncp.gov.br/api/consulta/v1/contratacoes/proposta"

    def fetch(self) -> list[Tender]:
        max_pages = int(self.settings.get("max_pages", 20))
        size = int(self.settings.get("page_size", 50))
        horizon = (date.today() + timedelta(days=int(self.settings.get("horizon_days", 90)))).strftime("%Y%m%d")
        out = []
        for page in range(1, max_pages + 1):
            resp = self.get(self.URL, params={"dataFinal": horizon, "pagina": page, "tamanhoPagina": size})
            if resp.status_code == 204 or not resp.content:
                break
            data = resp.json()
            rows = data.get("data") or []
            for r in rows:
                t = self.parse_row(r)
                if t:
                    out.append(t)
            if not rows or page >= int(data.get("totalPaginas") or 1):
                break
        log.info("PNCP Brazil: %s notices", len(out))
        return out

    def parse_row(self, r: dict):
        ctrl = r.get("numeroControlePNCP")
        title = (r.get("objetoCompra") or "").strip()
        if not ctrl or not title:
            return None
        url = r.get("linkSistemaOrigem") or ""
        m = ctrl.split("-")
        if len(m) == 3 and "/" in m[2]:  # CNPJ-1-SEQ/ANO
            seq, ano = m[2].split("/")
            url = f"https://pncp.gov.br/app/editais/{m[0]}/{ano}/{int(seq)}"
        org = (r.get("orgaoEntidade") or {}).get("razaoSocial") or ""
        return Tender(
            source=self.name, source_id=ctrl, title=title, url=url or "https://pncp.gov.br/app/editais",
            buyer=org.strip(), country="BR", description=(r.get("informacaoComplementar") or "")[:4000],
            published=_d(r.get("dataPublicacaoPncp")), deadline=_d(r.get("dataEncerramentoProposta")),
            value=r.get("valorTotalEstimado"), currency="BRL", language="pt", raw_ref=str(r.get("numeroCompra") or ""),
        )
