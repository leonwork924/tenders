"""Scoring sanity checks for non-Latin-script keywords and country naming."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tender_radar.config import load_config  # noqa: E402
from tender_radar.export import _country_name  # noqa: E402
from tender_radar.models import Tender  # noqa: E402
from tender_radar.scoring import Scorer  # noqa: E402

CFG = load_config(str(Path(__file__).resolve().parent.parent / "config.yaml"))
SCORER = Scorer(CFG)
MIN = float(CFG["run"]["min_score"])


def score(title, buyer=""):
    t = Tender(source="x", source_id="1", title=title, url="", buyer=buyer)
    return SCORER.score(t)[0]


def test_non_latin_titles_reach_threshold():
    cases = {
        "zh": "政府档案管理及档案数字化服务采购",
        "zh-tw": "辦公室搬遷服務案",
        "ja": "事務所移転作業一式",
        "ko": "사무실 이전 용역",
        "th": "จ้างบริการขนย้ายเฟอร์นิเจอร์และย้ายสำนักงาน",
        "ar": "خدمات الأرشفة وإدارة الوثائق للوزارة",
        "tr": "Arsivleme ve dokuman yonetimi hizmet alimi",
        "id": "Jasa pengarsipan dan digitalisasi arsip",
        "ru": "Услуги по переезду и архивное хранение документов",
        "vi": "Dịch vụ chuyển văn phòng và lưu trữ tài liệu",
    }
    for lang, title in cases.items():
        assert score(title) >= MIN, (lang, title, score(title))


def test_english_still_works_and_noise_stays_low():
    assert score("Records management and archive digitisation services") >= MIN
    assert score("Supply of office chairs and printer toner") < MIN
    assert score("数字化转型平台建设") < MIN  # generic "digital transformation" is not archiving


def test_country_names_are_canonical():
    assert _country_name("VNM") == "Vietnam"
    assert _country_name("KOR") == "South Korea"
    assert _country_name("TUR") == "Turkey"
    assert _country_name("CHI") == "Chile"
    assert _country_name("GUA") == "Guatemala"
