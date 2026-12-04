#!/usr/bin/env python3
"""Build each supported LSS artifact twice and compare OCI content and SBOMs."""
import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tarfile
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
PYTHON_IMAGE = "docker.io/library/python@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df"
COMPONENTS = {
    "crm-api": ("services/infra-composable-crm/api", "Dockerfile", "CRM_API_REVISION"),
    "crm-ui": ("services/infra-composable-crm/compose/crm-ui", "Dockerfile", "CRM_UI_REVISION"),
    "signals-worker": ("services/infra-excraper/compose/signals", "Dockerfile", "SIGNALS_WORKER_REVISION"),
    "mock": ("services/infra-sistenovo-qa/lss", "mock.Dockerfile", "SOURCE_REVISION"),
    "e2e": ("services/infra-sistenovo-qa/lss", "mock.Dockerfile", "SOURCE_REVISION"),
}


def digest_bytes(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalized_sbom(path):
    """Canonicalize document identity only; preserve packages, layers and dependencies."""
    data = copy.deepcopy(json.loads(path.read_text()))
    data.pop("serialNumber", None)
    data.pop("documentNamespace", None)
    if isinstance(data.get("metadata"), dict):
        data["metadata"].pop("timestamp", None)
        if isinstance(data["metadata"].get("creationInfo"), dict):
            data["metadata"]["creationInfo"].pop("created", None)
    if isinstance(data.get("creationInfo"), dict):
        data["creationInfo"].pop("created", None)

    def stable_purl(value):
        if not isinstance(value, str) or not value.startswith("pkg:"):
            return value
        parsed = urlsplit(value)
        query = [(key, item) for key, item in parse_qsl(parsed.query) if key != "package-id"]
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(query), parsed.fragment))

    def identity(component):
        locations = sorted(prop.get("value") for prop in component.get("properties", [])
                           if prop.get("name", "").endswith(":path"))
        return json.dumps({"purl": stable_purl(component.get("purl")), "name": component.get("name"),
                           "version": component.get("version"), "type": component.get("type"),
                           "locations": locations}, sort_keys=True)

    mapping = {}
    for component in data.get("components", []):
        old = component.get("bom-ref")
        if old:
            mapping[old] = "component-" + hashlib.sha256(identity(component).encode()).hexdigest()
    root = data.get("metadata", {}).get("component")
    if isinstance(root, dict):
        if root.get("bom-ref"):
            mapping[root["bom-ref"]] = "document-root"
        root.pop("name", None)  # Syft embeds the round-specific input archive filename here.

    def canonical(value):
        if isinstance(value, dict):
            return {key: canonical(item) for key, item in value.items()}
        if isinstance(value, list):
            return [canonical(item) for item in value]
        if isinstance(value, str):
            return mapping.get(value, stable_purl(value))
        return value

    data = canonical(data)
    if data.get("components"):
        data["components"].sort(key=lambda item: item.get("bom-ref", ""))
    for dependency in data.get("dependencies", []):
        if isinstance(dependency.get("dependsOn"), list):
            dependency["dependsOn"].sort()
    if data.get("dependencies"):
        data["dependencies"].sort(key=lambda item: item.get("ref", ""))
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode()


def oci_summary(path):
    """Return content identity and safe metadata without exporting image environments."""
    with tarfile.open(path) as archive:
        index = json.load(archive.extractfile("index.json"))
        manifest_digest = index["manifests"][0]["digest"]
        manifest_name = "blobs/sha256/" + manifest_digest.split(":", 1)[1]
        manifest = json.load(archive.extractfile(manifest_name))
        config_bytes = archive.extractfile(manifest["config"]["digest"].replace("sha256:", "blobs/sha256/")).read()
        config = json.loads(config_bytes)
    return {"image_digest": manifest_digest, "config_sha256": hashlib.sha256(config_bytes).hexdigest(),
            "created": config.get("created"), "layer_digests": manifest.get("layers", [])}


def execute(command, cwd, log, env=None):
    process = subprocess.run(command, cwd=cwd, env=env, text=True, capture_output=True, timeout=1200)
    with log.open("a") as stream:
        stream.write("$ " + " ".join(command) + "\n")
        stream.write(process.stdout + process.stderr + f"\nexit={process.returncode}\n")
    if process.returncode:
        raise RuntimeError(f"command failed: {command[0]} {command[1]}; inspect private build log")


def write_evidence(output, status, source, components, reason):
    evidence = {"schema_version": "lss-reproducibility-evidence-v1", "status": status,
                "source_commit": source, "platform": "linux/amd64", "components": components,
                "reason": reason,
                "normalization": "OCI exact; SBOM canonicalizes document time/name and deterministically remaps random IDs; packages/layers/dependencies preserved"}
    output.mkdir(parents=True, exist_ok=True)
    path = output / "evidence.json"
    path.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")
    path.chmod(0o600)
    print(json.dumps({"status": status, "evidence": str(path), "reason": reason}))
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source):
        parser.error("source must be a full commit SHA")
    if output.is_relative_to(ROOT) or (output.exists() and any(output.iterdir())):
        parser.error("output must be an empty private directory outside the repository")
    missing = [name for name in ("docker", "syft") if not shutil.which(name)]
    if missing:
        write_evidence(output, "BLOCKED", args.source, {}, "missing tools: " + ",".join(missing))
        return 2
    if subprocess.run(["docker", "buildx", "version"], capture_output=True).returncode:
        write_evidence(output, "BLOCKED", args.source, {}, "docker buildx unavailable")
        return 2
    if subprocess.run(["docker", "info"], capture_output=True, timeout=30).returncode:
        write_evidence(output, "BLOCKED", args.source, {}, "Docker daemon unavailable")
        return 2
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip()
    if actual != args.source or dirty:
        write_evidence(output, "BLOCKED", args.source, {}, "source must equal clean HEAD")
        return 2
    source_epoch = subprocess.check_output(["git", "show", "-s", "--format=%ct", actual], cwd=ROOT, text=True).strip()
    output.mkdir(parents=True, mode=0o700)
    log = output / "build.log"
    log.touch(mode=0o600)
    results = {}
    try:
        upstream = json.loads((ROOT / "services/infra-sistenovo-qa/lss/upstream-artifacts.json").read_text())
        for item in upstream["artifacts"].values():
            execute(["docker", "image", "pull", item["image_reference"]], ROOT, log)
        with tempfile.TemporaryDirectory(prefix="lss-reproducibility-", dir="/tmp") as temporary:
            for name, (context, dockerfile, revision_arg) in COMPONENTS.items():
                builds = []
                for round_number in (1, 2):
                    clean = Path(temporary) / f"{name}-source-{round_number}"
                    clean.mkdir()
                    archive = Path(temporary) / f"{name}-source-{round_number}.tar"
                    with archive.open("wb") as stream:
                        subprocess.run(["git", "archive", "--format=tar", actual], cwd=ROOT,
                                       stdout=stream, check=True, timeout=120)
                    execute(["tar", "-xf", str(archive), "-C", str(clean)], ROOT, log)
                    artifact = output / f"{name}-{round_number}.oci.tar"
                    sbom = output / f"{name}-{round_number}.cdx.json"
                    command = ["docker", "buildx", "build", "--no-cache", "--pull=false",
                               "--platform", "linux/amd64", "--provenance=false",
                               "--output", f"type=oci,dest={artifact},rewrite-timestamp=true",
                               "--build-arg", f"{revision_arg}={actual}"]
                    if name == "crm-ui":
                        command += ["--build-arg", "VITE_CRM_AUTH_ANON_KEY=",
                                    "--build-arg", "CRM_UI_RUNTIME_AUTH=0"]
                    if name in {"mock", "e2e"}:
                        command += ["--build-arg", f"PYTHON_IMAGE={PYTHON_IMAGE}"]
                    command += ["--file", str(clean / context / dockerfile),
                                str(clean / context)]
                    environment = dict(os.environ, SOURCE_DATE_EPOCH=source_epoch,
                                       DOCKER_BUILDKIT="1", SYFT_CHECK_FOR_APP_UPDATE="0")
                    execute(command, ROOT, log, environment)
                    execute(["syft", f"oci-archive:{artifact}", "-o", f"cyclonedx-json={sbom}"],
                            ROOT, log, environment)
                    summary = oci_summary(artifact)
                    normalized = output / f"{name}-{round_number}.normalized.json"
                    normalized.write_bytes(normalized_sbom(sbom))
                    builds.append({"oci_tar_sha256": digest_bytes(artifact), **summary,
                                   "normalized_sbom_sha256": digest_bytes(normalized),
                                   "sbom_sha256": digest_bytes(sbom)})
                reproduced = builds[0]["image_digest"] == builds[1]["image_digest"] and \
                    builds[0]["normalized_sbom_sha256"] == builds[1]["normalized_sbom_sha256"]
                results[name] = {"status": "REPRODUCED" if reproduced else "NON_DETERMINISTIC_CONTENT",
                                 "source_commit": actual, "image_digest": builds[0]["image_digest"],
                                 "normalized_sbom_sha256": builds[0]["normalized_sbom_sha256"],
                                 "config_equal": builds[0]["config_sha256"] == builds[1]["config_sha256"],
                                 "created_equal": builds[0]["created"] == builds[1]["created"],
                                 "layers_equal": builds[0]["layer_digests"] == builds[1]["layer_digests"],
                                 "builds": builds}
        for name, item in upstream["artifacts"].items():
            reference = item["image_reference"]
            artifact = output / f"{name}-upstream.docker.tar"
            sbom = output / f"{name}-upstream.cdx.json"
            execute(["docker", "image", "save", reference, "--output", str(artifact)], ROOT, log)
            execute(["syft", f"docker-archive:{artifact}", "-o", f"cyclonedx-json={sbom}"],
                    ROOT, log, dict(os.environ, SYFT_CHECK_FOR_APP_UPDATE="0"))
            normalized = output / f"{name}-upstream.normalized.json"
            normalized.write_bytes(normalized_sbom(sbom))
            results[name] = {"status": "PINNED_UPSTREAM", "sbom_verified": True,
                             "image_digest": reference.rsplit("@", 1)[1],
                             "source_commit": item.get("source_commit"),
                             "sbom_sha256": digest_bytes(sbom),
                             "normalized_sbom_sha256": digest_bytes(normalized)}
        complete = all(results[name]["status"] == "REPRODUCED" for name in COMPONENTS)
        write_evidence(output, "REPRODUCED" if complete else "NON_DETERMINISTIC_CONTENT",
                       actual, results, "two clean OCI builds compared")
        return 0 if complete else 1
    except (OSError, subprocess.SubprocessError, RuntimeError, KeyError, ValueError) as error:
        write_evidence(output, "FAILED", actual, results, str(error))
        return 1


if __name__ == "__main__":
    sys.exit(main())
