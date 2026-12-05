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

    print()

    if errors:
        print("VALIDATION FAILED:")

        for error in errors:
            print(f"- {error}")

        sys.exit(1)

    print("All schemas passed validation.")
    sys.exit(0)


if __name__ == "__main__":
    main()
