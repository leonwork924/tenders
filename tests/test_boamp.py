from datetime import date

from tender_radar.sources.boamp import BoampSource, build_where


def test_where_clause_filters_dates_and_keywords():
    w = build_where(date(2026, 11, 27), 'archivage OR "gestion documentaire" OR demenagement')
    assert w.startswith('dateparution >= "2026-11-27" AND (')
    assert 'search(objet,"gestion documentaire")' in w and 'search(objet,"demenagement")' in w


def test_where_clause_without_keywords():
    assert build_where(date(2026, 11, 27), "") == 'dateparution >= "2026-11-27"'


def test_fetch_uses_newest_first_and_maps_fields(monkeypatch):
    s = BoampSource("boamp", {"query": "demenagement", "page_size": 100, "max_pages": 2}, {"lookback_days": 3})
    seen = {}

    class R:
        def json(self):
            return {"records": [{"record": {"fields": {
                "idweb": "26-1", "objet": "Prestations de déménagement", "dateparution": date.today().isoformat(),
                "nomacheteur": "Ville de Clamart", "nature_libelle": "Avis de marché",
                "datelimitereponse": "2027-01-10T10:00:00+00:00", "url_avis": "https://www.boamp.fr/pages/avis/?q=idweb:26-1"}}},
                {"record": {"fields": {"idweb": "26-2", "objet": "Résultat", "dateparution": date.today().isoformat(),
                "nature_libelle": "Résultat de marché"}}}]}

    def fake_get(url, **kw):
        seen.update(kw["params"])
        return R()

    monkeypatch.setattr(s, "get", fake_get)
    out = s.fetch()
    assert seen["order_by"] == "dateparution desc" and "search(objet" in seen["where"]
    assert len(out) == 1 and out[0].buyer == "Ville de Clamart" and str(out[0].deadline) == "2027-01-10"


def test_silent_empty_source_is_flagged(tmp_path):
    import pytest
    from tender_radar.db import Database
    from tender_radar.pipeline import _check_not_silently_empty

    class Src:
        name = "boamp"
        settings = {"fail_if_empty_days": 4}

    db = Database(str(tmp_path / "t.sqlite3"))
    with pytest.raises(RuntimeError):
        _check_not_silently_empty(db, Src, [])          # never produced anything
    _check_not_silently_empty(db, Src, ["x"])           # returned rows: fine
