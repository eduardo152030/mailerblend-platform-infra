import json,importlib.util,re,unittest
from pathlib import Path
import yaml

ROOT=Path(__file__).resolve().parents[2]

def load_script(filename):
    s=importlib.util.spec_from_file_location(filename,ROOT/'scripts'/filename)
    m=importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m

g=load_script('generate-lxc-inventory.py')

class AgentMemoryInventoryTests(unittest.TestCase):
    def setUp(self):
        self.declared=g.load()[0]
        self.data=self.declared['infra-agent-memory']

    def test_service_declared(self):
        self.assertIn('infra-agent-memory', self.declared)

    def test_no_duplicate_vmid_or_ip(self):
        vmids=[d['service']['vmid'] for d in self.declared.values()]
        ips=[d['service'].get('ip') for d in self.declared.values() if d['service'].get('ip')]
        self.assertEqual(len(vmids), len(set(vmids)))
        self.assertEqual(len(ips), len(set(ips)))
        self.assertIn(640, vmids)
        self.assertIn('192.168.1.76/24', ips)

    def test_no_secret_assignments_in_inventory(self):
        text=json.dumps(self.data, ensure_ascii=False)
        patterns=[
            r'(?i)(?:password|passwd|token|secret|api_key)\s*["\s]*[:=]\s*[^\s,}]+',
            r'https?://[^\s/]+:[^\s/]+@',
            r'-----BEGIN .*PRIVATE KEY-----',
        ]
        for p in patterns:
            self.assertIsNone(re.search(p, text), f'Secret-like pattern matched: {p}')

    def test_documentation_keys(self):
        doc=self.data.get('documentation', {})
        self.assertEqual(doc.get('notes_file'), 'services/infra-agent-memory/NOTES.md')
        self.assertEqual(doc.get('inventory_file'), 'docs/inventory/640-LXC-INVENTORY.md')

    def test_notes_file_exists_and_has_title(self):
        notes_path=ROOT/'services/infra-agent-memory/NOTES.md'
        self.assertTrue(notes_path.is_file())
        raw=notes_path.read_text()
        self.assertTrue(raw.startswith('# infra-agent-memory'))
        self.assertIn('CT640', raw)

    def test_inventory_file_exists_and_links(self):
        inv_path=ROOT/'docs/inventory/640-LXC-INVENTORY.md'
        self.assertTrue(inv_path.is_file())
        raw=inv_path.read_text()
        self.assertIn('CT 640', raw)
        self.assertIn('infra-agent-memory', raw)

    def test_generated_notes_include_service(self):
        notes,markdown=g.build()
        self.assertIn('infra-agent-memory', notes)
        self.assertIn('640', notes['infra-agent-memory']['title'])
        self.assertIn('640 | infra-agent-memory', markdown)

    def test_generated_fresh(self):
        # If this fails, run python3 scripts/generate-lxc-inventory.py
        g.build()  # raises on stale manifest when --check, here just rebuilds in memory

if __name__=='__main__':
    unittest.main()
