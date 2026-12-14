"""Prueba sin red de aprovisionamiento y protección frente a corrupción."""
import hashlib
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


class ProvisionTest(unittest.TestCase):
    def test_rebuild(self):
        provision = runpy.run_path(str(Path(__file__).with_name('provision-e4b.py')))['provision']
        files = [(name, name, hashlib.sha256(name.encode()).hexdigest())
                 for name in ('model', 'projector')]

        def download(cmd, check):
            self.assertTrue(check)
            Path(cmd[-2]).write_bytes(cmd[-1].split('/')[-1].encode())

        with tempfile.TemporaryDirectory() as tmp, patch.dict(provision.__globals__, FILES=files), \
                patch('subprocess.run', side_effect=download) as curl:
            root = Path(tmp) / 'models'
            provision(root)
            provision(root)
            self.assertEqual(curl.call_count, 2)
            projector = root / 'projector'
            projector.write_bytes(b'bad')
            with self.assertRaises(ValueError):
                provision(root)
            self.assertEqual(projector.read_bytes(), b'bad')
            projector.unlink()
            curl.side_effect = lambda cmd, check: Path(cmd[-2]).write_bytes(b'bad')
            with self.assertRaises(ValueError):
                provision(root)
            self.assertFalse(projector.exists())


if __name__ == '__main__':
    unittest.main()
