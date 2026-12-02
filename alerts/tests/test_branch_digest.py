import json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "alerts"))
import branch_digest as bd

def test_digest_cadence_and_content(tmp_path):
    bd.DATA = tmp_path
    assert bd.main(["--force"]) == 0
    out = json.loads((tmp_path / "outbox.json").read_text())
    assert out and all(o["id"].startswith("BRANCH-DIGEST:") and o["to"] == [] for o in out)
    assert all("?country=" in o["body"] and "TEST MODE" in o["body"] for o in out)
    assert not any("santa fe" in o["body"].lower() for o in out)
    n = len(out)
    assert bd.main([]) == 0  # trop tot -> rien de plus
    assert len(json.loads((tmp_path / "outbox.json").read_text())) == n
