"""Regression: France Télévisions 'Déménagement des salariés' (TED 786505-2026) was missed.

Root cause: FT~("a" OR "b") behaves like AND on TED, so the text half of the
query matched almost nothing and only listed CPV codes caught notices; the
notice's only CPV was 63000000, which was not listed.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tender_radar.config import load_config  # noqa: E402
from tender_radar.models import Tender  # noqa: E402
from tender_radar.scoring import Scorer  # noqa: E402
from tender_radar.sources.ted import build_expert_query  # noqa: E402

CFG = load_config(str(Path(__file__).resolve().parent.parent / "config.yaml"))
MIN = float(CFG["run"]["min_score"])


def test_query_contains_cpv_and_terms():
    q = build_expert_query(CFG["sources"]["ted"])
    assert "63000000" in q
    assert 'FT~("déménagement")' in q and 'FT~("demenagement")' in q
    assert 'FT~("mobilité géographique")' in q


def test_no_or_inside_a_single_ft_clause():
    q = build_expert_query(CFG["sources"]["ted"])
    for clause in re.findall(r'FT~\((.*?)\)(?= OR | AND |\)|$)', q):
        assert " OR " not in clause, clause


def test_france_tv_demenagement_scores_above_min():
    t = Tender(source="ted", source_id="786505-2026",
               title="Déménagement des salariés et prestations associées",
               url="", buyer="France Télévisions", cpv="63000000")
    assert Scorer(CFG).score(t)[0] >= MIN


def test_real_ted_record_is_converted_and_scored():
    """Record as returned by api.ted.europa.eu on 2026-11-30 (trimmed)."""
    from tender_radar.sources.ted import TedSource

    record = {
        "publication-number": "786505-2026",
        "notice-type": "cn-standard",
        "publication-date": "2026-11-12+01:00",
        "deadline-receipt-request": ["2026-12-10T12:00:00+01:00"],
        "classification-cpv": ["63000000", "63000000"],
        "buyer-name": {"fra": ["France Télévisions"]},
        "buyer-country": ["FRA"],
        "notice-title": {"eng": "France – Supporting and auxiliary transport services; travel agencies services – Déménagement des salariés et prestations associées"},
        "description-proc": {"fra": "Déménagement des salariés et prestations associées"},
        "description-lot": {"fra": ["Mobilité nationale ( France métropolitaine)", "Mobilité vers ou de l’Outre-mer et Internationale", "Accompagnement à la recherche de logement et services associés"]},
    }
    t = TedSource("ted", CFG["sources"]["ted"], CFG["run"])._to_tender(record)
    assert t is not None and str(t.deadline) == "2026-12-10" and t.buyer == "France Télévisions"
    assert Scorer(CFG).score(t)[0] >= MIN
