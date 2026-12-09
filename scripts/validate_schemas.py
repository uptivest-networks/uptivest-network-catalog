import json
import sys
from pathlib import Path
from urllib.parse import urljoin

from jsonschema import Draft202012Validator
from referencing import Registry, Resource


ROOT_DIR = Path(__file__).resolve().parent.parent
SCHEMAS_DIR = ROOT_DIR / "schemas"

SCHEMA_FILES = [
    "network.schema.json",
    "asset.schema.json",
    "project.schema.json",
    "source-reference.schema.json",
    "chainlist-network.schema.json",
    "trustwallet-assets-info.schema.json",
    "source-reconciliation.schema.json",
]


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def validate_json_files():
    schemas = {}
    errors = []

    for filename in SCHEMA_FILES:
        path = SCHEMAS_DIR / filename

        if not path.exists():
            errors.append(f"Missing schema file: {filename}")
            continue

        try:
            schemas[filename] = load_json(path)
            print(f"[OK] Valid JSON: {filename}")

        except json.JSONDecodeError as error:
            errors.append(
                f"Invalid JSON in {filename}: "
                f"line {error.lineno}, column {error.colno}"
            )

    return schemas, errors


def validate_schema_structure(schemas):
    errors = []

    for filename, schema in schemas.items():
        try:
            Draft202012Validator.check_schema(schema)
            print(f"[OK] Valid schema: {filename}")

        except Exception as error:
            errors.append(
                f"Invalid schema {filename}: {error}"
            )

    return errors


def build_reference_registry(schemas):
    registry = Registry()
    errors = []

    for filename, schema in schemas.items():
        schema_id = schema.get("$id")

        if not isinstance(schema_id, str) or not schema_id:
            errors.append(
                f"Missing or invalid $id in {filename}"
            )
            continue

        try:
            resource = Resource.from_contents(schema)

            registry = registry.with_resource(
                schema_id,
                resource
            )

        except Exception as error:
            errors.append(
                f"Cannot register schema {filename}: {error}"
            )

    return registry, errors


def collect_references(value, base_uri, references):
    if isinstance(value, dict):

        current_base = base_uri

        schema_id = value.get("$id")

        if isinstance(schema_id, str):
            current_base = urljoin(current_base, schema_id)

        ref = value.get("$ref")

        if isinstance(ref, str):
            references.append((ref, current_base))

        for item in value.values():
            collect_references(
                item,
                current_base,
                references
            )

    elif isinstance(value, list):

        for item in value:
            collect_references(
                item,
                base_uri,
                references
            )


def validate_catalog_data(schemas, registry):
    errors = []

    catalog_path = ROOT_DIR / "catalog" / "networks.json"

    if not catalog_path.exists():
        return [
            f"Missing catalog file: {catalog_path}"
        ]

    try:
        catalog_data = load_json(catalog_path)

    except json.JSONDecodeError as error:
        return [
            f"Invalid JSON in catalog/networks.json: "
            f"line {error.lineno}, column {error.colno}"
        ]

    schema = schemas.get("chainlist-network.schema.json")

    if schema is None:
        return [
            "Missing chainlist-network.schema.json"
        ]

    try:
        validator = Draft202012Validator(
            schema,
            registry=registry
        )

        for error in validator.iter_errors(catalog_data):
            location = ".".join(
                str(part) for part in error.absolute_path
            )

            if not location:
                location = "<root>"

            errors.append(
                f"Catalog validation error at {location}: "
                f"{error.message}"
            )

    except Exception as error:
        errors.append(
            f"Catalog validation failed unexpectedly: {error}"
        )

    if not errors:
        print(
            f"[OK] Catalog data validated: "
            f"{len(catalog_data)} network records"
        )

    return errors
def validate_trustwallet_assets_data(schemas, registry):
    errors = []

    assets_root = (
        ROOT_DIR
        / "sources"
        / "trust-wallet"
        / "assets"
        / "blockchains"
    )

    if not assets_root.exists():
        return [
            "Missing Trust Wallet Assets directory: "
            f"{assets_root}"
        ]

    schema = schemas.get(
        "trustwallet-assets-info.schema.json"
    )

    if schema is None:
        return [
            "Missing trustwallet-assets-info.schema.json"
        ]

    files = sorted(
        assets_root.glob("*/info/info.json")
    )

    if not files:
        return [
            "No Trust Wallet Assets info.json files found."
        ]

    try:
        validator = Draft202012Validator(
            schema,
            registry=registry
        )

    except Exception as error:
        return [
            f"Cannot create Trust Wallet Assets validator: {error}"
        ]

    valid_count = 0

    for path in files:
        try:
            data = load_json(path)

        except json.JSONDecodeError as error:
            errors.append(
                f"Invalid JSON in {path.relative_to(ROOT_DIR)}: "
                f"line {error.lineno}, column {error.colno}"
            )
            continue

        except OSError as error:
            errors.append(
                f"Cannot read {path.relative_to(ROOT_DIR)}: {error}"
            )
            continue

        try:
            file_errors = list(
                validator.iter_errors(data)
            )

        except Exception as error:
            errors.append(
                f"Validation failed for "
                f"{path.relative_to(ROOT_DIR)}: {error}"
            )
            continue

        if file_errors:
            for error in file_errors:
                location = ".".join(
                    str(part) for part in error.absolute_path
                )

                if not location:
                    location = "<root>"

                errors.append(
                    f"Trust Wallet validation error in "
                    f"{path.relative_to(ROOT_DIR)} "
                    f"at {location}: {error.message}"
                )

        else:
            valid_count += 1

    invalid_count = len(files) - valid_count

    print(
        f"[OK] Trust Wallet Assets files checked: {len(files)}"
    )

    print(
        f"[OK] Trust Wallet Assets valid: {valid_count}"
    )

    print(
        f"[INFO] Trust Wallet Assets invalid: {invalid_count}"
    )

    return errors
def validate_reconciliation_data(schemas, registry):
    import hashlib

    errors = []

    reconciliation_path = (
        ROOT_DIR
        / "reconciliation"
        / "trust-wallet-assets-wallet-core.json"
    )

    wallet_core_path = (
        ROOT_DIR
        / "sources"
        / "trust-wallet"
        / "wallet-core"
        / "registry.json"
    )

    assets_root = (
        ROOT_DIR
        / "sources"
        / "trust-wallet"
        / "assets"
        / "blockchains"
    )

    if not reconciliation_path.exists():
        return ["Missing reconciliation file."]

    schema = schemas.get(
        "source-reconciliation.schema.json"
    )

    if schema is None:
        return ["Missing source-reconciliation.schema.json"]

    try:
        data = load_json(reconciliation_path)
        wallet_records = load_json(wallet_core_path)

    except Exception as error:
        return [f"Cannot load reconciliation sources: {error}"]

    validator = Draft202012Validator(
        schema,
        registry=registry
    )

    for error in validator.iter_errors(data):
        location = ".".join(
            str(part) for part in error.absolute_path
        ) or "<root>"

        errors.append(
            f"Reconciliation schema error at "
            f"{location}: {error.message}"
        )

    if errors:
        return errors

    def normalized_sha256(path):
        content = path.read_bytes().replace(
            b"\r\n",
            b"\n"
        )

        return hashlib.sha256(content).hexdigest()

    wallet_source = data["sources"]["walletCore"]

    if wallet_source["rawDataReference"] != (
        "sources/trust-wallet/wallet-core/registry.json"
    ):
        errors.append(
            "Unexpected Wallet Core source reference."
        )
    else:
        actual_hash = normalized_sha256(wallet_core_path)

        if actual_hash != wallet_source["sha256"]:
            errors.append(
                "Wallet Core registry SHA-256 mismatch."
            )

    wallet_records_by_id = {
        str(record.get("id")): record
        for record in wallet_records
    }

    checked_assets = set()

    for index, match in enumerate(data["matches"], start=1):

        wallet = match["walletCore"]
        assets = match["trustWalletAssets"]

        wallet_id = str(wallet["id"])

        source_wallet = wallet_records_by_id.get(wallet_id)

        if source_wallet is None:
            errors.append(
                f"Match {index}: Wallet Core record "
                f"not found: {wallet_id}"
            )
            continue

        wallet_fields = (
            "id",
            "name",
            "blockchain",
            "symbol",
            "coinId",
        )

        for field in wallet_fields:
            if source_wallet.get(field) != wallet.get(field):
                errors.append(
                    f"Match {index}: Wallet Core field "
                    f"mismatch: {field}"
                )

        if wallet["rawDataRecordKey"] != f"id={wallet_id}":
            errors.append(
                f"Match {index}: Invalid Wallet Core record key."
            )

        if wallet["rawDataSha256"] != wallet_source["sha256"]:
            errors.append(
                f"Match {index}: Wallet Core record hash "
                f"does not match source hash."
            )

        directory = assets["directory"]

        if directory in checked_assets:
            errors.append(
                f"Match {index}: Duplicate Assets directory: "
                f"{directory}"
            )
            continue

        checked_assets.add(directory)

        expected_reference = (
            "sources/trust-wallet/assets/blockchains/"
            f"{directory}/info/info.json"
        )

        if assets["rawDataReference"] != expected_reference:
            errors.append(
                f"Match {index}: Invalid Assets source reference."
            )
            continue

        assets_path = (
            assets_root
            / directory
            / "info"
            / "info.json"
        )

        if not assets_path.exists():
            errors.append(
                f"Match {index}: Assets file not found: "
                f"{assets_path}"
            )
            continue

        try:
            source_assets = load_json(assets_path)

        except Exception as error:
            errors.append(
                f"Match {index}: Cannot read Assets file: {error}"
            )
            continue

        assets_fields = (
            "name",
            "symbol",
            "website",
            "explorer",
        )

        for field in assets_fields:
            if source_assets.get(field) != assets.get(field):
                errors.append(
                    f"Match {index}: Trust Wallet Assets "
                    f"field mismatch: {field}"
                )

        if assets["rawDataRecordKey"] != (
            f"directory={directory}"
        ):
            errors.append(
                f"Match {index}: Invalid Assets record key."
            )

        actual_assets_hash = normalized_sha256(assets_path)

        if actual_assets_hash != assets["rawDataSha256"]:
            errors.append(
                f"Match {index}: Assets SHA-256 mismatch "
                f"for {directory}."
            )

    # --------------------------------------------------
    # Validate unmatched Wallet Core records
    # --------------------------------------------------

    unmatched_records = data.get(
        "unmatchedSourceRecords",
        []
    )

    unmatched_wallet_ids = set()
    matched_wallet_ids = {
        str(match["walletCore"]["id"])
        for match in data["matches"]
    }

    actual_assets_count = len(
        list(assets_root.glob("*/info/info.json"))
    )

    for index, unmatched in enumerate(
        unmatched_records,
        start=1
    ):
        wallet = unmatched["walletCore"]
        wallet_id = str(wallet["id"])

        if wallet_id in matched_wallet_ids:
            errors.append(
                f"Unmatched record {index}: Wallet Core ID "
                f"already exists in matches: {wallet_id}"
            )

        if wallet_id in unmatched_wallet_ids:
            errors.append(
                f"Unmatched record {index}: Duplicate "
                f"Wallet Core ID: {wallet_id}"
            )

        unmatched_wallet_ids.add(wallet_id)

        source_wallet = wallet_records_by_id.get(wallet_id)

        if source_wallet is None:
            errors.append(
                f"Unmatched record {index}: Wallet Core "
                f"record not found: {wallet_id}"
            )
            continue

        for field in (
            "id",
            "name",
            "blockchain",
            "symbol",
            "coinId",
        ):
            if source_wallet.get(field) != wallet.get(field):
                errors.append(
                    f"Unmatched record {index}: Wallet Core "
                    f"field mismatch: {field}"
                )

        if wallet["rawDataReference"] != (
            "sources/trust-wallet/wallet-core/registry.json"
        ):
            errors.append(
                f"Unmatched record {index}: Invalid "
                f"Wallet Core source reference."
            )

        if wallet["rawDataRecordKey"] != f"id={wallet_id}":
            errors.append(
                f"Unmatched record {index}: Invalid "
                f"Wallet Core record key."
            )

        if wallet["rawDataSha256"] != wallet_source["sha256"]:
            errors.append(
                f"Unmatched record {index}: Wallet Core "
                f"record hash does not match source hash."
            )

        search_scope = unmatched["searchScope"]

        if search_scope["recordsChecked"] != actual_assets_count:
            errors.append(
                f"Unmatched record {index}: Search scope "
                f"record count mismatch. Expected "
                f"{actual_assets_count}, found "
                f"{search_scope['recordsChecked']}."
            )

    if not errors:
        print(
            "[OK] Unmatched Wallet Core records verified: "
            f"{len(unmatched_records)} records"
        )

        print(
            "[OK] Trust Wallet Assets search scope verified: "
            f"{actual_assets_count} files"
        )

    if not errors:
        print(
            f"[OK] Reconciliation schema validated: "
            f"{len(data['matches'])} matches"
        )

        print(
            "[OK] Wallet Core source hash and records verified."
        )

        print(
            "[OK] Trust Wallet Assets records and hashes verified: "
            f"{len(checked_assets)} files"
        )

    return errors

def validate_references(schemas, registry):
    errors = []

    for filename, schema in schemas.items():

        references = []

        base_uri = schema.get("$id", "")

        collect_references(
            schema,
            base_uri,
            references
        )

        for ref, current_base in references:

            try:
                registry.resolver(
                    base_uri=current_base
                ).lookup(ref)

                print(
                    f"[OK] Resolved reference: "
                    f"{filename} -> {ref}"
                )

            except Exception as error:
                errors.append(
                    f"Unresolved reference in {filename}: "
                    f"{ref} ({error})"
                )

    return errors


def main():
    print("Starting UpTiVest schema validation...\n")

    schemas, errors = validate_json_files()

    if errors:
        print("\nVALIDATION FAILED:")

        for error in errors:
            print(f"- {error}")

        sys.exit(1)

    errors.extend(
        validate_schema_structure(schemas)
    )

    registry, registry_errors = build_reference_registry(
        schemas
    )

    errors.extend(registry_errors)

    if not registry_errors:
        errors.extend(
            validate_references(schemas, registry)
        )

        errors.extend(
            validate_catalog_data(schemas, registry)
        )

        errors.extend(
            validate_trustwallet_assets_data(
                schemas,
                registry
            )
        )
        errors.extend(
            validate_reconciliation_data(
                schemas,
                registry
            )
        )

    print()

    if errors:
        print("VALIDATION FAILED:")

        for error in errors:
            print(f"- {error}")

        sys.exit(1)

    print("All schemas and source data passed validation.")
    sys.exit(0)


if __name__ == "__main__":
    main()
