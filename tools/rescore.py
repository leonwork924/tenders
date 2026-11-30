"""Re-score every stored tender with the current keywords/config (after tuning).

    python tools/rescore.py            # write new scores into the database
    python tools/rescore.py --dry-run  # only print the before/after summary
"""
import argparse
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tender_radar.config import load_config  # noqa: E402
from tender_radar.models import Tender  # noqa: E402
from tender_radar.scoring import Scorer  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--config", default="config.yaml")
    a = ap.parse_args()
    cfg = load_config(a.config)
    scorer, mn = Scorer(cfg), float(cfg["run"]["min_score"])
    con = sqlite3.connect(cfg["database"]["path"])
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT uid, source, source_id, title, buyer, description, cpv, score FROM tenders").fetchall()
    before = after = changed = 0
    drop = Counter()
    for r in rows:
        t = Tender(source=r["source"], source_id=r["source_id"], title=r["title"] or "", url="",
                   buyer=r["buyer"] or "", description=r["description"] or "", cpv=r["cpv"] or "")
        s, matched = scorer.score(t)
        old = r["score"] or 0
        before += old >= mn
        after += s >= mn
        if old >= mn > s:
            drop[r["source"]] += 1
        if abs(s - old) > 1e-9:
            changed += 1
            if not a.dry_run:
                con.execute("UPDATE tenders SET score=?, matched=? WHERE uid=?", (s, matched, r["uid"]))
    if not a.dry_run:
        con.commit()
    print(f"{len(rows)} tenders, {changed} scores changed; >= min_score: {before} -> {after}")
    print("dropped below min_score by source:", dict(drop.most_common(8)))


if __name__ == "__main__":
    main()
