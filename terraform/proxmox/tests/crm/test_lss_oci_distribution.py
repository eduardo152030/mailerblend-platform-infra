import hashlib
import importlib.util
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "scripts/package-lss-oci-distribution.py"
spec = importlib.util.spec_from_file_location("lss_oci_distribution", MODULE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def digest(value):
    return hashlib.sha256(value).hexdigest()


def add_bytes(archive, name, value):
    info = tarfile.TarInfo(name)
    info.size = len(value)
    archive.addfile(info, io.BytesIO(value))


class OCIDistributionTests(unittest.TestCase):
    def make_archives(self, root):
        layer = b"synthetic-layer"
        diff_id = "sha256:" + digest(layer)
        config = json.dumps({"architecture": "amd64", "os": "linux",
                             "rootfs": {"diff_ids": [diff_id]}}).encode()
        manifest = json.dumps({"config": {"digest": "sha256:" + digest(config)},
                               "layers": [{"digest": "sha256:" + digest(layer)}]}).encode()
        manifest_digest = "sha256:" + digest(manifest)
        index = json.dumps({"manifests": [{"digest": manifest_digest,
                                           "platform": {"architecture": "amd64", "os": "linux"}}]}).encode()
        oci = root / "synthetic.oci.tar"
        with tarfile.open(oci, "w") as archive:
            add_bytes(archive, "oci-layout", b'{"imageLayoutVersion":"1.0.0"}')
            add_bytes(archive, "index.json", index)
            add_bytes(archive, "blobs/sha256/" + digest(config), config)
            add_bytes(archive, "blobs/sha256/" + digest(manifest), manifest)
            add_bytes(archive, "blobs/sha256/" + digest(layer), layer)
        expected = {"image_digest": manifest_digest, "builds": [{
            "config_sha256": digest(config), "layer_digests": [{"digest": "sha256:" + digest(layer)}]}]}
        identity = module.verify_oci(oci, expected)
        docker = root / "synthetic.docker.tar"
        with tarfile.open(docker, "w") as archive:
            add_bytes(archive, "config.json", config)
            add_bytes(archive, "layer.tar", layer)
            add_bytes(archive, "manifest.json", json.dumps([{"Config": "config.json", "Layers": ["layer.tar"]}]).encode())
        self.assertTrue(module.verify_docker_archive(docker, identity))
        return oci, docker, expected, identity

    def test_oci_and_docker_transport_preserve_config_and_layers(self):
        with tempfile.TemporaryDirectory() as directory:
            oci, docker, expected, identity = self.make_archives(Path(directory))
            self.assertEqual(identity["image_config_digest"], expected["builds"][0]["config_sha256"])
            self.assertEqual(identity["platform"], "linux/amd64")
            self.assertNotIn("rootfs", identity)

    def test_docker29_compressed_blob_layout_is_verified(self):
        with tempfile.TemporaryDirectory() as directory:
            _, _, _, identity = self.make_archives(Path(directory))
            layer = b"synthetic-layer"
            path = Path(directory) / "compressed.docker.tar"
            layer_name = "blobs/sha256/" + digest(layer)
            with tarfile.open(Path(directory) / "synthetic.docker.tar") as original:
                config_bytes = original.extractfile("config.json").read()
            with tarfile.open(path, "w") as archive:
                add_bytes(archive, "config.json", config_bytes)
                add_bytes(archive, layer_name, layer)
                add_bytes(archive, "manifest.json", json.dumps([{"Config": "config.json", "Layers": [layer_name]}]).encode())
            self.assertTrue(module.verify_docker_archive(path, identity))

    def test_tampered_config_or_layer_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            oci, docker, expected, identity = self.make_archives(Path(directory))
            expected["builds"][0]["config_sha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "config"):
                module.verify_oci(oci, expected)
            identity["docker_diff_ids"] = ["sha256:" + "0" * 64]
            with self.assertRaisesRegex(ValueError, "DiffID"):
                module.verify_docker_archive(docker, identity)

    def test_ct637_loader_verifies_without_build_or_global_mutation(self):
        loader = (ROOT / "services/infra-sistenovo-qa/lss/load_distributed_images.py").read_text()
        self.assertIn("verify_docker_archive", loader)
        self.assertIn("sistenovo-crm-qa_qa_postgres", loader)
        self.assertIn("len(running) != 10", loader)
        self.assertIn("docker_image_id", loader)
        for forbidden in ("docker build", "buildx\" build", "system prune", "volume rm", "compose down"):
            self.assertNotIn(forbidden, loader)

    def test_workflow_distributes_exact_payloads_privately(self):
        workflow = (ROOT.parents[1] / ".github/workflows/lss-artifacts.yml").read_text()
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("package-lss-oci-distribution.py", workflow)
        self.assertIn("*.oci.tar", workflow)
        self.assertIn("deployment-manifest.json", workflow)
        self.assertIn("retention-days: 30", workflow)
        self.assertIn("permissions:\n  contents: read", workflow)


if __name__ == "__main__":
    unittest.main()
