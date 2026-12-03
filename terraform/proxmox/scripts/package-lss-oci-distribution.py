#!/usr/bin/env python3
"""Package exact verified OCI images and compatible Docker archives without rebuilding."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tarfile

COMPONENTS = ("crm-api", "crm-ui", "signals-worker", "mock", "e2e")


def sha_stream(stream):
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def blob(archive, digest):
    algorithm, value = digest.split(":", 1)
    if algorithm != "sha256":
        raise ValueError("only sha256 OCI blobs supported")
    stream = archive.extractfile("blobs/sha256/" + value)
    if stream is None:
        raise ValueError("missing OCI blob")
    return stream


def verify_oci(path, expected):
    if "builds" not in expected:
        expected = {"image_digest": expected["platform_manifest_digest"],
                    "builds": [{"config_sha256": expected["image_config_digest"],
                                "layer_digests": [{"digest": value} for value in expected["oci_layer_digests"]]}]}
    with tarfile.open(path) as archive:
        index_bytes = archive.extractfile("index.json").read()
        index = json.loads(index_bytes)
        if len(index.get("manifests", [])) != 1:
            raise ValueError("exactly one platform manifest required")
        descriptor = index["manifests"][0]
        manifest_digest = descriptor["digest"]
        if manifest_digest != expected["image_digest"]:
            raise ValueError("OCI platform manifest differs from build evidence")
        manifest_bytes = blob(archive, manifest_digest).read()
        if hashlib.sha256(manifest_bytes).hexdigest() != manifest_digest.split(":", 1)[1]:
            raise ValueError("platform manifest content hash mismatch")
        manifest = json.loads(manifest_bytes)
        config_bytes = blob(archive, manifest["config"]["digest"]).read()
        config_digest = hashlib.sha256(config_bytes).hexdigest()
        if config_digest != expected["builds"][0]["config_sha256"]:
            raise ValueError("image config differs from build evidence")
        config = json.loads(config_bytes)
        if (config.get("os"), config.get("architecture")) != ("linux", "amd64"):
            raise ValueError("unexpected image platform")
        layer_digests = []
        for layer in manifest.get("layers", []):
            if sha_stream(blob(archive, layer["digest"])) != layer["digest"].split(":", 1)[1]:
                raise ValueError("OCI layer content hash mismatch")
            layer_digests.append(layer["digest"])
        if layer_digests != [row["digest"] for row in expected["builds"][0]["layer_digests"]]:
            raise ValueError("OCI layers differ from build evidence")
    return {"platform_manifest_digest": manifest_digest, "image_config_digest": config_digest,
            "oci_layer_digests": layer_digests,
            "docker_diff_ids": config["rootfs"]["diff_ids"], "platform": "linux/amd64",
            "oci_index_json_sha256": hashlib.sha256(index_bytes).hexdigest()}


def verify_docker_archive(path, identity):
    with tarfile.open(path) as archive:
        manifests = json.load(archive.extractfile("manifest.json"))
        if len(manifests) != 1:
            raise ValueError("Docker archive must contain one image")
        manifest = manifests[0]
        config_bytes = archive.extractfile(manifest["Config"]).read()
        if hashlib.sha256(config_bytes).hexdigest() != identity["image_config_digest"]:
            raise ValueError("Docker transport changed image config")
        if len(manifest["Layers"]) != len(identity["docker_diff_ids"]):
            raise ValueError("Docker layer count mismatch")
        compressed = identity.get("oci_layer_digests", [])
        for index, name in enumerate(manifest["Layers"]):
            actual = "sha256:" + sha_stream(archive.extractfile(name))
            if name.startswith("blobs/sha256/") and compressed:
                if actual != compressed[index]:
                    raise ValueError("Docker transport changed an OCI compressed layer")
            elif actual != identity["docker_diff_ids"][index]:
                raise ValueError("Docker transport changed a layer DiffID")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute:
        parser.error("explicit --execute required")
    evidence = json.loads(args.evidence.read_text())
    if evidence.get("status") != "REPRODUCED":
        raise ValueError("only REPRODUCED evidence can be distributed")
    source = evidence.get("source_commit")
    if not isinstance(source, str) or len(source) != 40:
        raise ValueError("full source commit required")
    records = {}
    for name in COMPONENTS:
        expected = evidence["components"].get(name, {})
        if expected.get("status") != "REPRODUCED" or expected.get("source_commit") != source:
            raise ValueError("component evidence/source mismatch: " + name)
        oci = args.evidence.parent / f"{name}-1.oci.tar"
        identity = verify_oci(oci, expected)
        if not oci.is_file():
            raise ValueError("missing source OCI: " + name)
        records[name] = {**identity, "source_commit": source, "oci_archive": oci.name,
                         "oci_archive_sha256": hashlib.sha256(oci.read_bytes()).hexdigest(),
                         "oci_archive_bytes": oci.stat().st_size,
                         "transport_identity": "Exact OCI manifest, config and layers; Docker image ID is observed and verified separately after import"}
    manifest = {"schema_version": "lss-oci-distribution-v1", "source_commit": source,
                "platform": "linux/amd64", "components": records,
                "retention_days": 30, "distribution": "private GitHub Actions artifacts"}
    output = args.evidence.parent / "deployment-manifest.json"
    output.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    output.chmod(0o600)
    print(json.dumps({"result": "PASS", "source_commit": source,
                      "components": {name: row["platform_manifest_digest"] for name, row in records.items()}}))


if __name__ == "__main__":
    main()
