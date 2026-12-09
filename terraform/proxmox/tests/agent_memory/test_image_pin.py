import hashlib,json,subprocess,unittest
from pathlib import Path
import urllib.request

ROOT=Path(__file__).resolve().parents[2]
COMPOSE=ROOT/'services/infra-agent-memory/compose.yml'

VERSION='3.7.4'
EXPECTED_TARBALL_SHA256='45e29934f9c25f8a09f5a62d0a90e33a54bb60f2f800e5ea44e4778f560e27dd'
RELEASE_URL=f'https://github.com/akitaonrails/ai-memory/releases/download/v{VERSION}/ai-memory-linux-x86_64.tar.gz'

class AgentMemoryImagePinTests(unittest.TestCase):
    def test_compose_contains_sha256_digest(self):
        text=COMPOSE.read_text()
        self.assertIn(f'akitaonrails/ai-memory:{VERSION}@sha256:', text)

    def test_docker_manifest_digest_matches_compose(self):
        # Requires Docker and network. Skip if Docker unavailable.
        try:
            subprocess.run(['docker','version'],check=True,capture_output=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            self.skipTest('Docker not available')
        proc=subprocess.run(
            ['docker','manifest','inspect',f'docker.io/akitaonrails/ai-memory:{VERSION}'],
            capture_output=True,text=True,check=True)
        manifest=json.loads(proc.stdout)
        amd64=[m for m in manifest.get('manifests',[]) if m.get('platform',{}).get('architecture')=='amd64']
        self.assertEqual(len(amd64),1)
        digest=amd64[0]['digest']
        text=COMPOSE.read_text()
        self.assertIn(digest, text)

    def test_release_tarball_checksum_matches_documented(self):
        # Download release asset and verify SHA-256. Requires network.
        try:
            data=urllib.request.urlopen(RELEASE_URL,timeout=60).read()
        except Exception as e:
            self.skipTest(f'Network/download unavailable: {e}')
        sha=hashlib.sha256(data).hexdigest()
        self.assertEqual(sha, EXPECTED_TARBALL_SHA256)

if __name__=='__main__':
    unittest.main()
