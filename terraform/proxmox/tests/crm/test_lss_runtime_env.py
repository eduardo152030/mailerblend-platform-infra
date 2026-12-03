import importlib.util
import stat
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "services/infra-sistenovo-qa/lss/prepare_runtime_env.py"
spec = importlib.util.spec_from_file_location("lss_runtime_env", MODULE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class RuntimeEnvironmentTests(unittest.TestCase):
    def test_separate_private_credentials_and_immutable_images(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image_text = "".join(f"{key}=sha256:{'%064x' % i}\n" for i, key in enumerate(module.IMAGE_KEYS, 1))
            integrated_keys, rehearsal_keys = module.create(root, image_text)
            integrated = dict(line.split("=", 1) for line in (root / "lss-integrated.env").read_text().splitlines())
            rehearsal = dict(line.split("=", 1) for line in (root / "lss-rehearsal.env").read_text().splitlines())
            self.assertEqual(set(integrated), set(integrated_keys))
            self.assertEqual(set(rehearsal), set(rehearsal_keys))
            self.assertNotIn("QA_DB_PASSWORD", integrated)
            self.assertNotIn("LSS_REHEARSAL_PASSWORD", integrated)
            self.assertNotEqual(integrated["LSS_POSTGRES_ADMIN_PASSWORD"], rehearsal["LSS_REHEARSAL_PASSWORD"])
            for path in (root / "lss-integrated.env", root / "lss-rehearsal.env"):
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            with self.assertRaises(FileExistsError):
                module.create(root, image_text)

    def test_incomplete_or_duplicate_images_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                module.create(Path(directory), "LSS_REDIS_IMAGE=sha256:" + "0" * 64 + "\n")


if __name__ == "__main__":
    unittest.main()
