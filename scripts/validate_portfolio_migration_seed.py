"""Validate a local portfolio migration seed without writing to the database."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.schemas.portfolio_migration import PortfolioMigrationSeed


def validate_seed(path: Path) -> PortfolioMigrationSeed:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return PortfolioMigrationSeed.model_validate(payload)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="Path to a local migration seed JSON file")
    args = parser.parse_args()

    seed = validate_seed(args.path)
    summary = {
        "account": seed.account.ref,
        "data_cutoff_date": seed.metadata.data_cutoff_date.isoformat(),
        "instrument_count": len(seed.instruments),
        "position_snapshot_count": len(seed.position_snapshots),
        "trade_candidate_count": len(seed.trade_candidates),
        "journal_count": len(seed.journals),
        "database_writes": 0,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
