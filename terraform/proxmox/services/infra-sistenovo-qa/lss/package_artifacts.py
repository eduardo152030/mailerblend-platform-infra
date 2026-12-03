#!/usr/bin/env python3
"""Create a deterministic, secret-free LSS QA artifact provenance manifest."""
import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

REQUIRED_COMPONENTS = {"crm-api", "crm-ui", "n8n", "signals-worker", "mock", "e2e"}
SHA = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")


def component(value):
    fields = value.split("=", 3)
    if len(fields) != 4:
        raise argparse.ArgumentTypeError("component must be name=source_sha=image_tag=image_ref")
    name, source, tag, reference = fields
    if name not in REQUIRED_COMPONENTS or not SHA.fullmatch(source):
        raise argparse.ArgumentTypeError("unknown component or invalid source SHA: " + name)
    if not tag or tag == "latest" or "@sha256:" not in reference:
        raise argparse.ArgumentTypeError("immutable non-latest image required: " + name)
    digest = reference.rsplit("@", 1)[1]
    if not DIGEST.fullmatch(digest):
        raise argparse.ArgumentTypeError("invalid OCI digest: " + name)
    return name, {"source_commit": source, "image_tag": tag,
                  "image_reference": reference, "image_digest": digest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--component", action="append", required=True, type=component)
    parser.add_argument("--input", action="append", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--build-config", required=True)
    parser.add_argument("--migration-version", required=True)
    parser.add_argument("--compose-version", required=True)
    parser.add_argument("--workflow-export-version", required=True)
    parser.add_argument("--fixture-version", required=True)
    parser.add_argument("--source-date-epoch", required=True, type=int)
    args = parser.parse_args()
    components = dict(args.component)
    if set(components) != REQUIRED_COMPONENTS or len(args.component) != len(components):
        parser.error("exactly one entry for every required component is required")
    inputs = []
    for path in sorted(set(args.input), key=lambda p: str(p)):
        if not path.is_file() or path.name == ".env" or "secret" in path.name.lower():
            parser.error("input must be a non-secret regular file: " + str(path))
        content = path.read_bytes()
        inputs.append({"path": str(path), "sha256": hashlib.sha256(content).hexdigest(),
                       "size_bytes": len(content)})
    manifest = {
        "schema_version": "lss-qa-artifact-manifest-v1",
        "source_date_utc": datetime.fromtimestamp(
            args.source_date_epoch, timezone.utc).isoformat().replace("+00:00", "Z"),
        "build_configuration": args.build_config,
        "migration_version": args.migration_version,
        "compose_definition_version": args.compose_version,
        "workflow_export_version": args.workflow_export_version,
        "fixture_version": args.fixture_version,
        "components": components,
        "inputs": inputs,
        "verification_scope": "references and checksums only; registry/image content requires independent verification",
    }
    serialized = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    manifest["manifest_payload_sha256"] = hashlib.sha256(serialized.encode()).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(str(error)) from None
