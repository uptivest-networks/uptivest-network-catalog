import hashlib
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parent.parent
TREE_FILE = Path.home() / "Downloads" / "trustwallet-blockchain-files.txt"

SOURCE_BASE_URL = (
    "https://raw.githubusercontent.com/"
    "trustwallet/assets/master/blockchains"
)

OUTPUT_ROOT = (
    REPOSITORY_ROOT
    / "sources"
    / "trust-wallet"
    / "assets"
    / "blockchains"
)

REPORT_FILE = (
    REPOSITORY_ROOT
    / "trustwallet-assets-download-report.json"
)

MAX_ATTEMPTS = 5
TIMEOUT_SECONDS = 60


def get_blockchain_names():
    if not TREE_FILE.exists():
        raise FileNotFoundError(f"Tree file not found: {TREE_FILE}")

    names = set()

    for line in TREE_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()

        parts = line.split("/")

        if (
            len(parts) == 4
            and parts[0] == "blockchains"
            and parts[2:] == ["info", "info.json"]
        ):
            names.add(parts[1])

    return sorted(names)


def download_file(blockchain):
    relative_path = f"{blockchain}/info/info.json"
    url = f"{SOURCE_BASE_URL}/{relative_path}"

    destination = OUTPUT_ROOT / relative_path
    destination.parent.mkdir(parents=True, exist_ok=True)

    last_error = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            request = urllib.request.Request(
                url,
                headers={"User-Agent": "UpTiVest-Network-Catalog/1.0"},
            )

            with urllib.request.urlopen(
                request,
                timeout=TIMEOUT_SECONDS,
            ) as response:
                content = response.read()

            # Verify that the downloaded content is valid JSON.
            json.loads(content.decode("utf-8"))

            # Preserve the original source bytes without normalization.
            destination.write_bytes(content)

            sha256 = hashlib.sha256(content).hexdigest()

            return {
                "blockchain": blockchain,
                "path": str(destination.relative_to(REPOSITORY_ROOT)).replace("\\", "/"),
                "url": url,
                "sha256": sha256,
                "status": "SUCCESS",
                "error": None,
            }

        except Exception as error:
            last_error = str(error)

            if attempt < MAX_ATTEMPTS:
                delay = min(2 ** attempt, 30)
                print(
                    f"Retry {attempt}/{MAX_ATTEMPTS - 1}: "
                    f"{blockchain} ({last_error})"
                )
                time.sleep(delay)

    return {
        "blockchain": blockchain,
        "path": str(destination.relative_to(REPOSITORY_ROOT)).replace("\\", "/"),
        "url": url,
        "sha256": None,
        "status": "FAILED",
        "error": last_error,
    }


def main():
    names = get_blockchain_names()

    print(f"Found blockchain directories: {len(names)}")
    print(f"Output directory: {OUTPUT_ROOT}")
    print()

    results = []

    for index, blockchain in enumerate(names, start=1):
        print(f"[{index}/{len(names)}] Downloading {blockchain}...")

        result = download_file(blockchain)
        results.append(result)

        if result["status"] == "SUCCESS":
            print(f"  OK - SHA256: {result['sha256']}")
        else:
            print(f"  FAILED - {result['error']}")

    successful = sum(
        1 for result in results
        if result["status"] == "SUCCESS"
    )

    failed = len(results) - successful

    report = {
        "source": "Trust Wallet Assets",
        "repository": "https://github.com/trustwallet/assets",
        "branch": "master",
        "file_pattern": "blockchains/<blockchain>/info/info.json",
        "total": len(results),
        "successful": successful,
        "failed": failed,
        "results": results,
    }

    REPORT_FILE.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print()
    print("====================================")
    print(f"Total:      {len(results)}")
    print(f"Successful: {successful}")
    print(f"Failed:     {failed}")
    print(f"Report:     {REPORT_FILE}")
    print("====================================")


if __name__ == "__main__":
    main()