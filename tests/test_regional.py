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
