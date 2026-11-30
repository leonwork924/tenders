from tender_radar.brief import build_brief

def test_brief_flags():
    b = build_brief({"title": "Records Management and Digitisation Services",
        "description": "Bidders must hold ISO 27001 and provide a bid bond. Site visit mandatory. Framework agreement 4 years.",
        "matched": "records_management(12.0): x | digitisation(12.0): y | support(0.9): z",
        "deadline": "2026-12-20", "value": 40000000, "currency": "EUR"})
    assert "Archiving / records management" in b["lines"] and "Support services" not in b["lines"]
    for r in ["ISO 27001 / information security", "Bid / performance guarantee", "Site visit / briefing", "Framework / multi-year contract"]:
        assert r in b["requirements"]
    assert "Deadline: 2026-12-20" in b["headline"]

def test_brief_empty():
    assert build_brief({"title": "x", "description": ""})["requirements"] == []

def test_brief_french():
    assert "Bid / performance guarantee" in build_brief({"title":"Archivage","description":"Garantie de soumission exigée"})["requirements"]
