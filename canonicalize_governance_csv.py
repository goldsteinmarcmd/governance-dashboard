#!/usr/bin/env python3
"""Rename governance CSV headers to canonical year-labeled column names."""
from __future__ import annotations

import sys
from pathlib import Path

from refresh_utils import canonicalize_csv_headers

DEFAULT_CSV = Path(__file__).resolve().parent / "governence_data_enriched_acs2022.csv"


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_CSV
    if not path.exists():
        print(f"Missing {path}", file=sys.stderr)
        sys.exit(1)
    n = canonicalize_csv_headers(path)
    print(f"Canonicalized {n} column header(s) in {path.name}")


if __name__ == "__main__":
    main()
