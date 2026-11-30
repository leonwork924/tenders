from tender_radar.sources.regional import EtimadSource, TenderNedSource, PolandBzpSource

RUN = {}

def test_etimad_row():
    s = EtimadSource("etimad_ksa", {}, RUN)
    t = s.parse_row({"tenderId": 1125368, "tenderName": "توريد قطع غيار", "agencyName": "وزارة",
                     "tenderIdString": "abc", "submitionDate": "2026-11-30T09:58:59.94",
                     "lastOfferPresentationDate": "2026-12-20T10:00:00", "referenceNumber": "26113"})
    assert t.country == "SA" and t.source_id == "1125368" and str(t.deadline) == "2026-12-20"
    assert "STenderId=abc" in t.url

def test_tenderned_filters_type():
    s = TenderNedSource("tenderned_nl", {}, RUN)
    row = {"publicatieId": "451470", "typePublicatie": {"code": "AAO"}, "aanbestedingNaam": "X",
           "opdrachtgeverNaam": "Evides", "publicatieDatum": "2026-11-29", "sluitingsDatum": "2027-01-15T12:00:00"}
    assert s.parse_row(row, {"AAO"}).country == "NL"
    row["typePublicatie"] = {"code": "AGO"}
    assert s.parse_row(row, {"AAO"}) is None

def test_poland_row():
    s = PolandBzpSource("poland_bzp", {}, RUN)
    t = s.parse_row({"bzpNumber": "2026/BZP 00563217", "tenderId": "ocds-148610-1", "orderObject": "Dostawa licencji",
                     "organizationName": "Uniwersytet", "organizationCountry": "PL",
                     "cpvCode": "48000000-8 (Pakiety)", "publicationDate": "2026-11-27T05:46:40Z",
                     "submittingOffersDate": "2026-12-07T10:00:00Z"})
    assert t.cpv == "48000000" and str(t.deadline) == "2026-12-07" and t.url.endswith("ocds-148610-1")


def test_canada_row():
    from tender_radar.sources.regional import CanadaBuysSource
    s = CanadaBuysSource("canadabuys", {}, RUN)
    t = s.parse_row({"title-titre-eng": "Records digitisation", "referenceNumber-numeroReference": "MX-1",
                     "tenderStatus-appelOffresStatut-eng": "Open", "tenderClosingDate-appelOffresDateCloture": "2026-12-21T14:00:00",
                     "noticeURL-URLavis-eng": "https://x/y", "amendmentNumber-numeroModification": "002"})
    assert t.country == "CA" and str(t.deadline) == "2026-12-21" and "amend. 002" in t.raw_ref
    assert s.parse_row({"title-titre-eng": "x", "referenceNumber-numeroReference": "2", "tenderStatus-appelOffresStatut-eng": "Cancelled"}) is None


def test_pncp_row():
    from tender_radar.sources.regional import PncpBrazilSource
    s = PncpBrazilSource("pncp_brazil", {}, RUN)
    t = s.parse_row({"numeroControlePNCP": "12345678000199-1-000042/2026", "objetoCompra": "Serviço de arquivo",
                     "orgaoEntidade": {"razaoSocial": "Prefeitura"}, "dataEncerramentoProposta": "2026-12-10T10:00:00", "valorTotalEstimado": 1000.0})
    assert t.url.endswith("/12345678000199/2026/42") and t.currency == "BRL"


def test_malformed_ocds_release_does_not_fail_publisher():
    from tender_radar.sources.open_sources import OcpRegistrySource
    import gzip, io, json
    good = {"ocid": "ocds-1", "date": "2099-01-01", "tender": {"title": "Records digitisation", "tenderPeriod": {"endDate": "2099-02-01"}}}
    bad = {"ocid": "ocds-2", "date": "2099-01-01", "buyer": "Some Ministry", "tender": {"title": "Archiving", "tenderPeriod": {"endDate": "2099-02-01"}}}
    payload = gzip.compress(("\n".join(json.dumps(x) for x in (good, bad)) + "\n").encode())

    class Resp:
        raw = io.BytesIO(payload)
        def raise_for_status(self): pass
        def close(self): pass

    s = OcpRegistrySource("x", {"registry_id": 1, "country": "AU"}, {"lookback_days": 3, "request_timeout": 5})
    s.session.get = lambda *a, **k: Resp()
    out = s.fetch()
    assert [t.source_id for t in out] == ["ocds-1"]
