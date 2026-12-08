import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
REPOSITORY = ROOT.parents[1]
GUIDE = REPOSITORY / 'como hablar con mac.md'


class DocumentationAndPolicyTests(unittest.TestCase):
    def test_guide_has_26_sections_and_only_implemented_commands(self):
        text = GUIDE.read_text()
        self.assertTrue(text.startswith('# Cómo hablar con Mac\n'))
        for number in range(1, 27):
            self.assertIn(f'## {number}.', text)
        for command in (
            'mac-ai chat', 'mac-ai agent', 'mac-ai status', 'mac-ai doctor',
            'mac-ai test', 'mac-ai models', 'mac-ai help', 'mac-ai --version',
            'mac-ai chat --file prompt.md', 'mac-ai agent --file task.md',
            'mac-ai agent --continue', 'mac-ai agent --session',
        ):
            self.assertIn(command, text)
        self.assertNotIn('`mac-ai connect`', text)
        self.assertNotIn('`mac-ai disconnect`', text)
        self.assertIn('HTTP', text)
        self.assertIn('no cifra', text)
        self.assertIn('qwen4-35b-a3b-ud-iq4_xs', text)
        self.assertIn('Thinking OFF', text)

    def test_policy_is_fail_closed_and_version_is_pinned(self):
        policy = json.loads((ROOT / 'scripts/mac-ai/opencode.jsonc').read_text())
        self.assertEqual(policy['model'], 'mac/qwen4-35b-a3b-ud-iq4_xs')
        model = policy['provider']['mac']['models']['qwen4-35b-a3b-ud-iq4_xs']
        self.assertEqual(model['limit'], {'context': 65536, 'output': 4096})
        self.assertTrue(model['tool_call'])
        self.assertEqual(policy['permission']['edit'], 'ask')
        self.assertEqual(policy['permission']['bash']['*'], 'ask')
        self.assertEqual(policy['permission']['external_directory'], 'deny')
        self.assertEqual(policy['permission']['webfetch'], 'deny')
        for command in ('git push *', 'git merge *', 'terraform apply *', 'ssh *', 'sudo *', 'rm -rf *'):
            self.assertEqual(policy['permission']['bash'][command], 'deny')
        package = json.loads((ROOT / 'scripts/mac-ai/package.json').read_text())
        lock = json.loads((ROOT / 'scripts/mac-ai/package-lock.json').read_text())
        self.assertEqual(package['dependencies']['opencode-ai'], '1.19.6')
        self.assertTrue(lock['packages']['node_modules/opencode-ai']['resolved'].endswith('opencode-ai-1.19.6.tgz'))


if __name__ == '__main__':
    unittest.main()
