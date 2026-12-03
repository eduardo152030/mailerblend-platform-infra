import hashlib
import importlib.util
import json
import re
import subprocess
import tempfile
import tarfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
LSS = ROOT / "services/infra-sistenovo-qa/lss"
VERIFY = ROOT / "scripts/verify-lss-reproducibility.py"
PACKAGER = LSS / "package_artifacts.py"
NAMES = ("crm-api", "crm-ui", "n8n", "signals-worker", "mock", "e2e")
SOURCE = "a" * 40
DIGEST = "sha256:" + "b" * 64


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ArtifactDefinitionTests(unittest.TestCase):
    def test_lockfiles_cover_direct_dependencies_with_hashes(self):
        for directory in (ROOT / "services/infra-composable-crm/api",
                          ROOT / "services/infra-excraper/compose/signals"):
            direct = (directory / "requirements.txt").read_text().splitlines()
            locked = (directory / "requirements.lock").read_text()
            self.assertIn("--hash=sha256:", locked)
            for requirement in direct:
                name = re.split(r"[=<>!\[]", requirement.strip(), 1)[0]
                if name:
                    self.assertRegex(locked, rf"(?mi)^{re.escape(name)}==[^ \\]+")

    def test_supported_images_have_immutable_bases_and_no_startup_install(self):
        paths = [ROOT / "services/infra-composable-crm/api/Dockerfile",
                 ROOT / "services/infra-composable-crm/compose/crm-ui/Dockerfile",
                 ROOT / "services/infra-excraper/compose/signals/Dockerfile"]
        for path in paths:
            text = path.read_text()
            self.assertNotIn("pip install --no-cache-dir --upgrade", text)
            if path.name == "Dockerfile" and "/api/" in str(path) or path.parent.name == "signals":
                self.assertIn("compileall -q -f", text)
                self.assertIn("--invalidation-mode checked-hash", text)
            for line in text.splitlines():
                if line.startswith("FROM "):
                    self.assertIn("@sha256:", line, path)
        compose = (ROOT / "services/infra-excraper/compose/docker-compose.yml").read_text()
        signals = compose.split("  signals-worker:", 1)[1].split("  redis:", 1)[0]
        self.assertNotIn("pip install", signals)
        self.assertIn("SIGNALS_WORKER_IMAGE:?", signals)
        self.assertIn("redis@sha256:c1e88455", compose)
        mock = (LSS / "mock.Dockerfile").read_text()
        self.assertNotIn("py_compile", mock)
        self.assertIn("PYTHON_IMAGE", mock)
        self.assertNotIn("FROM ${PYTHON_IMAGE:?", mock)

    def test_upstream_registry_contract_is_complete(self):
        data = json.loads((LSS / "upstream-artifacts.json").read_text())
        for name in ("n8n", "postgresql", "redis", "python-build-base"):
            item = data["artifacts"][name]
            self.assertRegex(item["image_reference"], r"@sha256:[0-9a-f]{64}$")
        self.assertEqual(data["artifacts"]["n8n"]["source_commit"],
                         "89e17ea540e980bdd3e5f75ab8d30241c9c317ee")

    def test_sbom_normalization_only_removes_document_metadata(self):
        module = load(VERIFY, "lss_verify_test")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sbom.json"
            path.write_text(json.dumps({"bomFormat": "CycloneDX", "serialNumber": "random",
                "documentNamespace": "random", "metadata": {"timestamp": "now"},
                "components": [{"name": "synthetic", "version": "1"}]}))
            normalized = json.loads(module.normalized_sbom(path))
            self.assertNotIn("serialNumber", normalized)
            self.assertNotIn("timestamp", normalized["metadata"])
            self.assertEqual(normalized["components"], [{"name": "synthetic", "version": "1"}])

    def test_clean_archive_context_is_module_relative(self):
        text = VERIFY.read_text()
        self.assertIn('str(clean / context / dockerfile)', text)
        self.assertNotIn('clean / "terraform/proxmox" / context', text)
        self.assertIn('f"{name}-source-{round_number}"', text)

    def test_sbom_random_ids_and_archive_name_are_canonical_but_layers_are_not_hidden(self):
        module = load(VERIFY, "lss_verify_ids_test")
        with tempfile.TemporaryDirectory() as directory:
            outputs = []
            for suffix in ("one", "two"):
                path = Path(directory) / f"{suffix}.json"
                path.write_text(json.dumps({
                    "bomFormat": "CycloneDX", "metadata": {"component": {
                        "bom-ref": "root-" + suffix, "name": "/tmp/round-" + suffix}},
                    "components": [{"bom-ref": "component-" + suffix, "name": "pkg", "version": "1",
                        "purl": "pkg:pypi/pkg@1?package-id=" + suffix,
                        "properties": [{"name": "syft:location:0:path", "value": "/pkg"},
                                       {"name": "syft:location:0:layerID", "value": "sha256:layer"}]}],
                    "dependencies": [{"ref": "component-" + suffix, "dependsOn": []}],
                }))
                outputs.append(module.normalized_sbom(path))
            self.assertEqual(outputs[0], outputs[1])
            data = json.loads(outputs[0])
            self.assertNotIn("name", data["metadata"]["component"])
            self.assertIn("sha256:layer", outputs[0].decode())
            second = Path(directory) / "two.json"
            changed = json.loads(second.read_text())
            changed["components"][0]["properties"][1]["value"] = "sha256:changed"
            second.write_text(json.dumps(changed))
            self.assertNotEqual(outputs[0], module.normalized_sbom(second))

    def test_oci_summary_preserves_config_and_layer_identity(self):
        module = load(VERIFY, "lss_verify_oci_test")
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / "image.tar"
            config = b'{"created":"1970-01-01T00:00:00Z"}'
            config_digest = "sha256:" + hashlib.sha256(config).hexdigest()
            manifest = json.dumps({"config": {"digest": config_digest}, "layers": [{"digest": "sha256:layer"}]}).encode()
            manifest_digest = "sha256:" + hashlib.sha256(manifest).hexdigest()
            index = json.dumps({"manifests": [{"digest": manifest_digest}]}).encode()
            with tarfile.open(artifact, "w") as output:
                for name, content in (("index.json", index),
                        ("blobs/sha256/" + manifest_digest[7:], manifest),
                        ("blobs/sha256/" + config_digest[7:], config)):
                    info = tarfile.TarInfo(name)
                    info.size = len(content)
                    output.addfile(info, __import__("io").BytesIO(content))
            summary = module.oci_summary(artifact)
            self.assertEqual(summary["image_digest"], manifest_digest)
            self.assertEqual(summary["created"], "1970-01-01T00:00:00Z")
            self.assertEqual(summary["layer_digests"], [{"digest": "sha256:layer"}])

    def test_missing_engine_is_blocked_with_evidence(self):
        module = load(VERIFY, "lss_verify_blocked_test")
        with tempfile.TemporaryDirectory() as directory, patch.object(module.shutil, "which", return_value=None):
            output = Path(directory) / "evidence"
            with patch.object(module.sys, "argv", [str(VERIFY), "--source", SOURCE, "--output", str(output)]):
                self.assertEqual(module.main(), 2)
            evidence = json.loads((output / "evidence.json").read_text())
            self.assertEqual(evidence["status"], "BLOCKED")
            self.assertEqual(evidence["source_commit"], SOURCE)


class VerifiedManifestTests(unittest.TestCase):
    def test_manifest_cross_checks_sboms_digests_and_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.yml"
            source.write_text("name: synthetic\n")
            evidence = {"status": "REPRODUCED", "components": {}}
            command = ["python3", str(PACKAGER), "--output", str(root / "manifest.json"),
                       "--input", str(source), "--build-config", "linux/amd64,locked",
                       "--migration-version", "28", "--compose-version", "lss-compose-v2",
                       "--workflow-export-version", "lss-workflows-v1", "--fixture-version", "lss-synthetic-v1",
                       "--source-date-epoch", "0", "--reproducibility-evidence", str(root / "evidence.json")]
            for name in NAMES:
                component_source = "89e17ea540e980bdd3e5f75ab8d30241c9c317ee" if name == "n8n" else SOURCE
                status = "PINNED_UPSTREAM" if name == "n8n" else "REPRODUCED"
                evidence["components"][name] = {"status": status, "source_commit": component_source,
                    "image_digest": DIGEST, "normalized_sbom_sha256": "c" * 64}
                sbom = root / f"{name}.cdx.json"
                sbom.write_text(json.dumps({"bomFormat": "CycloneDX", "components": [{"name": name}]}))
                command += ["--component", f"{name}={component_source}=candidate-{name}=local/{name}@{DIGEST}",
                            "--sbom", f"{name}={sbom}"]
            (root / "evidence.json").write_text(json.dumps(evidence))
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads((root / "manifest.json").read_text())
            self.assertEqual(len(manifest["components"]), 6)
            self.assertIn("two clean OCI/SBOM builds", manifest["verification_scope"])
            for item in manifest["components"].values():
                self.assertRegex(item["sbom_sha256"], r"^[0-9a-f]{64}$")
            evidence["components"]["crm-api"]["image_digest"] = "sha256:" + "d" * 64
            (root / "evidence.json").write_text(json.dumps(evidence))
            rejected = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn("digest mismatch", rejected.stderr)


if __name__ == "__main__":
    unittest.main()
