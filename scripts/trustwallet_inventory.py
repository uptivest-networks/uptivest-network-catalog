#!/usr/bin/env python3
"""
Build an inventory report of Trust Wallet blockchain directories and chainlist.json files.

Run from the root of uptivest-network-catalog:
    python scripts/trustwallet_inventory.py

The script only reads public GitHub data and writes:
    trustwallet-inventory-report.json
"""

import json
import re
import sys
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

API_ROOT = "https://api.github.com/repos/trustwallet/assets"
RAW_ROOT = "https://raw.githubusercontent.com/trustwallet/assets/master"
REGISTRY_URL = "https://raw.githubusercontent.com/trustwallet/wallet-core/master/registry.json"
OUTPUT_FILE = "trustwallet-inventory-report.json"
TIMEOUT_SECONDS = 30
USER_AGENT = "UpTiVest-TrustWallet-Inventory/1.0"


def fetch_json(url, attempts=3):
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/vnd.github+json",
    }
    last_error = None
    for attempt in range(attempts):
        try:
            request = Request(url, headers=headers)
            with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                return json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
            if isinstance(exc, HTTPError) and exc.code == 404:
                raise
            if attempt < attempts - 1:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Could not fetch {url}: {last_error}")


def normalize(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def main():
    print("Trust Wallet inventory started.")
    print("1/3 Reading Trust Wallet registry...")
    registry = fetch_json(REGISTRY_URL)
    if not isinstance(registry, list):
        raise RuntimeError("Unexpected registry format: expected a JSON array.")

    registry_families = sorted({
        str(item.get("blockchain", "")).strip()
        for item in registry
        if isinstance(item, dict) and item.get("blockchain")
    }, key=str.lower)

    print(f"   Registry entries: {len(registry)}")
    print(f"   Registry blockchain families: {len(registry_families)}")

    print("2/3 Finding blockchain directories in Trust Wallet assets...")
    root = fetch_json(f"{API_ROOT}/git/trees/master")
    root_items = root.get("tree", [])
    blockchains_item = next(
        (item for item in root_items
         if item.get("type") == "tree" and item.get("path") == "blockchains"),
        None,
    )
    if not blockchains_item:
        raise RuntimeError("Could not find the blockchains directory in Trust Wallet assets.")

    blockchains_tree = fetch_json(
        f"{API_ROOT}/git/trees/{blockchains_item['sha']}"
    )
    directories = sorted(
        item["path"]
        for item in blockchains_tree.get("tree", [])
        if item.get("type") == "tree" and item.get("path")
    )
    print(f"   Blockchain directories: {len(directories)}")

    print("3/3 Checking for chainlist.json files...")
    chainlist_directories = []
    directory_check_errors = []

    for index, directory in enumerate(directories, start=1):
        url = f"{RAW_ROOT}/blockchains/{directory}/chainlist.json"
        try:
            fetch_json(url, attempts=2)
            chainlist_directories.append(directory)
            print(f"   [{index}/{len(directories)}] FOUND: {directory}")
        except HTTPError as exc:
            if exc.code != 404:
                directory_check_errors.append({
                    "directory": directory,
                    "error": f"HTTP {exc.code}",
                })
        except Exception as exc:
            directory_check_errors.append({
                "directory": directory,
                "error": str(exc),
            })

    normalized_directories = {normalize(name): name for name in directories}
    direct_matches = []
    unmatched_families = []

    for family in registry_families:
        key = normalize(family)
        match = normalized_directories.get(key)
        if match:
            direct_matches.append({
                "registryFamily": family,
                "directory": match,
                "hasChainlist": match in chainlist_directories,
            })
        else:
            unmatched_families.append(family)

    matched_directory_names = {
        item["directory"] for item in direct_matches
    }
    directories_without_direct_family_match = [
        name for name in chainlist_directories
        if name not in matched_directory_names
    ]

    report = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "sources": {
            "registry": REGISTRY_URL,
            "assetsRepository": "https://github.com/trustwallet/assets",
            "chainlistPattern": f"{RAW_ROOT}/blockchains/<directory>/chainlist.json",
        },
        "counts": {
            "registryEntries": len(registry),
            "registryFamilies": len(registry_families),
            "blockchainDirectories": len(directories),
            "chainlistDirectories": len(chainlist_directories),
            "directoryCheckErrors": len(directory_check_errors),
        },
        "registryFamilies": registry_families,
        "blockchainDirectories": directories,
        "chainlistDirectories": chainlist_directories,
        "directNameMatchCandidates": direct_matches,
        "unmatchedRegistryFamilies": unmatched_families,
        "chainlistDirectoriesWithoutDirectFamilyMatch":
            directories_without_direct_family_match,
        "directoryCheckErrors": directory_check_errors,
        "note": (
            "Name matches are candidates only. Similar names do not prove "
            "that a registry family and an assets directory represent the "
            "same blockchain. Review aliases and non-EVM families manually."
        ),
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)

    print("")
    print("Inventory completed.")
    print(f"Report saved to: {OUTPUT_FILE}")
    print(json.dumps(report["counts"], indent=2))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped by user.")
        sys.exit(130)
    except Exception as error:
        print(f"\nERROR: {error}", file=sys.stderr)
        sys.exit(1)
