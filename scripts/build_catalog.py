#!/usr/bin/env python3
"""Build a compact JSON array from ethereum-lists/chains archive."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path
from typing import Any

MIN_EXPECTED_NETWORKS = 1000
NETWORKS_SUFFIX = "/_data/chains/"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--license-output",
        type=Path,
        default=Path("UPSTREAM-LICENSE"),
    )
    args = parser.parse_args()

    if not args.archive.is_file():
        raise SystemExit(f"Archive not found: {args.archive}")

    records: list[dict[str, Any]] = []
    license_text: str | None = None

    with zipfile.ZipFile(args.archive) as archive:
        candidates = sorted(
            name
            for name in archive.namelist()
            if NETWORKS_SUFFIX in name
            and name.endswith(".json")
            and name.rsplit(NETWORKS_SUFFIX, 1)[-1].count("/") == 0
        )

        if not candidates:
            raise SystemExit("No _data/chains/*.json files found in archive.")

        for name in candidates:
            try:
                payload = json.loads(archive.read(name).decode("utf-8"))
            except Exception as exc:
                raise SystemExit(f"Invalid JSON in {name}: {exc}") from exc

            if not isinstance(payload, dict):
                raise SystemExit(f"Expected a JSON object in {name}.")

            # Keep source objects unchanged so the Android adapter can map
            # the same fields it maps from the upstream Chainlist response.
            records.append(payload)

        license_candidates = [
            name for name in archive.namelist()
            if name.count("/") == 1 and name.endswith("/LICENSE")
        ]
        if license_candidates:
            license_text = archive.read(license_candidates[0]).decode("utf-8")

    if len(records) < MIN_EXPECTED_NETWORKS:
        raise SystemExit(
            f"Refusing to publish only {len(records)} networks; "
            f"minimum safety threshold is {MIN_EXPECTED_NETWORKS}."
        )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(
        records,
        ensure_ascii=False,
        separators=(",", ":"),
    ) + "\n"
    args.output.write_text(serialized, encoding="utf-8")

    if license_text:
        args.license_output.parent.mkdir(parents=True, exist_ok=True)
        args.license_output.write_text(license_text, encoding="utf-8")

    size = args.output.stat().st_size
    print(f"Catalog generated: {len(records)} networks, {size} bytes")
    if not license_text:
        print("Warning: upstream LICENSE file was not found.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
