import importlib.util
import io
import os
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('mac_ai', ROOT / 'scripts/mac-ai/mac_ai.py')
mac_ai = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mac_ai)


class Input(io.StringIO):
    def __init__(self, value, tty=False):
        super().__init__(value)
        self.tty = tty

    def isatty(self):
        return self.tty


class Response:
    def __init__(self, lines=None):
        self.lines = lines or []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def __iter__(self):
        return iter(self.lines)


class MacAIUnitTests(unittest.TestCase):
    def test_qwen4_baseline_and_context_contract(self):
        self.assertEqual(mac_ai.BASE_URL, 'http://192.168.1.61:8080/v1')
        self.assertEqual(mac_ai.MODEL, 'qwen4-35b-a3b-ud-iq4_xs')
        self.assertEqual(mac_ai.MAX_CONTEXT_TOKENS, 57344)
        self.assertEqual(mac_ai.MAX_OUTPUT_TOKENS, 4096)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.key = self.root / 'api-key'
        self.key.write_text('synthetic-secret\n')
        self.key.chmod(0o600)
        self.config = {
            'base_url': mac_ai.BASE_URL,
            'model': mac_ai.MODEL,
            'key_file': str(self.key),
            'opencode_bin': str(self.root / 'opencode'),
            'opencode_config': str(self.root / 'opencode.jsonc'),
        }

    def test_credential_is_never_in_error_and_permissions_are_enforced(self):
        self.assertEqual(mac_ai.credential(self.config), 'synthetic-secret')
        self.key.chmod(0o644)
        with self.assertRaises(mac_ai.MacAIError) as result:
            mac_ai.credential(self.config)
        self.assertNotIn('synthetic-secret', str(result.exception))
        self.assertIn('0600', str(result.exception))

    def test_history_trimming_retains_system_and_latest_exchange(self):
        messages = [{'role': 'system', 'content': 'rules'}]
        for index in range(12):
            messages.extend([
                {'role': 'user', 'content': f'u{index}' + 'x' * 1000},
                {'role': 'assistant', 'content': f'a{index}' + 'y' * 1000},
            ])
        with patch.object(mac_ai, 'MAX_CONTEXT_TOKENS', 2000):
            result = mac_ai.trim_history(messages)
        self.assertEqual(result[0]['content'], 'rules')
        self.assertTrue(result[-1]['content'].startswith('a11'))
        self.assertLess(len(result), len(messages))

    def test_file_prompt_with_spaces_and_direct_multiline_are_preserved(self):
        path = self.root / 'directory with spaces' / 'prompt file.md'
        path.parent.mkdir()
        expected = 'first line\nsecond line\n'
        path.write_text(expected)
        with patch.object(mac_ai.sys, 'stdin', Input('', True)):
            self.assertEqual(mac_ai.read_prompt(SimpleNamespace(file=str(path), prompt=[])), expected)
            self.assertEqual(mac_ai.read_prompt(SimpleNamespace(file=None, prompt=['one\ntwo'])), 'one\ntwo')

    def test_stdin_is_used_when_no_prompt_is_given(self):
        with patch.object(mac_ai.sys, 'stdin', Input('stdin line 1\nstdin line 2\n')):
            self.assertEqual(mac_ai.read_prompt(SimpleNamespace(file=None, prompt=[])), 'stdin line 1\nstdin line 2\n')

    def test_streaming_parses_sse_and_retries_busy_slot(self):
        events = [
            b'data: {"choices":[{"delta":{"content":"Hola"}}]}\n',
            b'\n',
            b'data: {"choices":[{"delta":{"content":" Mac"}}]}\n',
            b'data: [DONE]\n',
        ]
        calls = []
        def fake_request(*args, **kwargs):
            calls.append(1)
            if len(calls) == 1:
                raise mac_ai.MacAIError('busy', 503)
            return Response(events)
        with patch.object(mac_ai, 'request', fake_request), patch.object(mac_ai.time, 'sleep'), patch('sys.stdout', new_callable=io.StringIO) as output:
            answer = mac_ai.stream_chat(self.config, [{'role': 'user', 'content': 'hola'}])
        self.assertEqual(answer, 'Hola Mac')
        self.assertEqual(len(calls), 2)
        self.assertIn('Hola Mac', output.getvalue())

    def test_models_uses_authenticated_get_without_body(self):
        response = Response()
        payload = {'data': [{'id': mac_ai.MODEL}]}
        with patch.object(mac_ai, 'request', return_value=response) as call, patch('json.load', return_value=payload):
            self.assertEqual(mac_ai.models(self.config), [mac_ai.MODEL])
        self.assertTrue(call.call_args.kwargs['authenticated'])
        self.assertNotIn('payload', call.call_args.kwargs)

    def test_agent_preserves_cwd_prompt_and_never_enables_auto(self):
        binary = Path(self.config['opencode_bin'])
        binary.write_text('#!/bin/sh\nexit 0\n')
        binary.chmod(0o700)
        Path(self.config['opencode_config']).write_text('{"permission": {"edit": "ask"}}')
        args = SimpleNamespace(file=None, prompt=['line one\nline two'], session=None, continue_session=False)
        calls = []
        def fake_call(command, cwd, env):
            calls.append((command, cwd, env))
            return 0
        with patch.object(mac_ai, 'load_config', return_value=self.config), patch.object(mac_ai, 'health', return_value=(True, 'HTTP 200')), patch.object(mac_ai, 'models', return_value=[mac_ai.MODEL]), patch.object(mac_ai.subprocess, 'call', fake_call), patch.object(mac_ai.sys, 'stdin', Input('', True)):
            self.assertEqual(mac_ai.command_agent(args), 0)
        command, cwd, env = calls[0]
        self.assertEqual(cwd, os.getcwd())
        self.assertEqual(command[-1], 'line one\nline two')
        self.assertNotIn('--auto', command)
        self.assertNotIn('OPENAI_API_KEY', env)
        self.assertIn('"edit": "ask"', env['OPENCODE_CONFIG_CONTENT'])

    def test_global_parser_has_only_implemented_commands(self):
        parsed = mac_ai.parser().parse_args(['agent', '--file', 'task.md'])
        self.assertEqual(parsed.file, 'task.md')
        self.assertFalse(parsed.continue_session)
        self.assertIsNone(parsed.session)


if __name__ == '__main__':
    unittest.main()
