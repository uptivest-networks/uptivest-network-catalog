import json
import sys
from pathlib import Path
from urllib.parse import urlparse


ROOT_DIR = Path(__file__).resolve().parent.parent
SCHEMAS_DIR = ROOT_DIR / "schemas"

SCHEMA_FILES = [
    "network.schema.json",
    "asset.schema.json",
    "project.schema.json",
    "source-reference.schema.json",
]


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def collect_refs(value):
    refs = []

    if isinstance(value, dict):
        for key, item in value.items():
            if key == "$ref" and isinstance(item, str):
                refs.append(item)
            else:
                refs.extend(collect_refs(item))

    elif isinstance(value, list):
        for item in value:
            refs.extend(collect_refs(item))

    return refs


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

    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        return [
            "Missing dependency: jsonschema. "
            "Install it with: pip install jsonschema"
        ]

    for filename, schema in schemas.items():
        try:
            Draft202012Validator.check_schema(schema)
            print(f"[OK] Valid schema: {filename}")

        except Exception as error:
            errors.append(
                f"Invalid schema {filename}: {error}"
            )

    return errors


def validate_references(schemas):
    errors = []

    for filename, schema in schemas.items():
        refs = collect_refs(schema)

        for ref in refs:
            if ref.startswith("#"):
                continue

            parsed = urlparse(ref)

            if parsed.scheme or parsed.netloc:
                errors.append(
                    f"Unsupported external reference in "
                    f"{filename}: {ref}"
                )
                continue

            target_name = parsed.path

            if not target_name:
                errors.append(
                    f"Invalid reference in {filename}: {ref}"
                )
                continue

            target_path = (SCHEMAS_DIR / target_name).resolve()

            if not target_path.is_relative_to(SCHEMAS_DIR.resolve()):
                errors.append(
                    f"Reference escapes schemas directory in "
                    f"{filename}: {ref}"
                )
                continue

            if not target_path.is_file():
                errors.append(
                    f"Broken reference in {filename}: {ref}"
                )
                continue

            print(
                f"[OK] Reference found: "
                f"{filename} -> {target_name}"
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

    errors.extend(validate_schema_structure(schemas))
    errors.extend(validate_references(schemas))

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
