import json
import os
import pathlib
import sys
import tempfile
import unittest

API = pathlib.Path(__file__).resolve().parents[2] / "services/infra-eva-assistant-bot/compose/api"
sys.path.insert(0, str(API))
from agent_notifications.contract import ContractError, normalize
from agent_notifications.identity import (
    IdentityRegistry, RegistryError, default_registry,
)
from agent_notifications.render import render, report_caption, split_message
from agent_notifications.security import AuthError, Settings, authenticate


def valid(agent="codex"):
    return {
        "notification_id": "11111111-1111-4111-8111-111111111111",
        "idempotency_key": "identity-key-001", "agent": agent, "project": "qa",
        "task_id": "task-1", "event": "TASK_COMPLETED", "severity": "SUCCESS",
        "title": "Synthetic identity QA", "summary": "Identity display checks",
        "task_status": "PASS", "timestamp": "2026-12-10T10:00:00+00:00",
    }


class DefaultRegistryDisplayTests(unittest.TestCase):
    def test_three_authenticated_identities_render_exact_contract_labels(self):
        expected = {"kimi": "KIMI_MOONSHOT_AI", "mac-ai": "MCA", "codex": "Codex"}
        registry = IdentityRegistry.load()
        for agent, display in expected.items():
            data, _ = normalize(valid(agent))
            text = render(data, registry=registry)
            self.assertIn(f"Agent: {display}", text)
            self.assertNotIn(f"Agent: {agent}\n", text)
            self.assertEqual(1, text.count("Agent:"))

    def test_document_caption_uses_same_display_name(self):
        registry = IdentityRegistry.load()
        data, _ = normalize(valid("mac-ai"))
        caption = report_caption(data, registry)
        self.assertIn("MCA", caption)
        self.assertIn(str(data["notification_id"]), caption)
        self.assertLessEqual(len(caption), 1024)

    def test_legacy_cline_is_explicit_and_unattributed(self):
        registry = IdentityRegistry.load()
        data, _ = normalize(valid("cline"))
        text = render(data, registry=registry)
        self.assertIn("Agent: cline (legacy, unattributed)", text)
        self.assertNotIn("KIMI_MOONSHOT_AI", text)
        self.assertNotIn("Agent: MCA", text)
        self.assertEqual("legacy", registry.resolve("cline").status)

    def test_unknown_identity_renders_raw_id_without_invented_label(self):
        registry = IdentityRegistry.load()
        self.assertNotIn("automation", registry)
        data, _ = normalize(valid("automation"))
        text = render(data, registry=registry)
        self.assertIn("Agent: automation", text)

    def test_fragmented_long_message_keeps_display_in_first_chunk(self):
        registry = IdentityRegistry.load()
        data = valid("kimi")
        data["full_result"] = "\n\n".join(f"Section {i}: " + "x" * 400 for i in range(40))
        data["delivery_format"] = "TEXT"
        normalized, _ = normalize(data)
        chunks = split_message(render(normalized, registry=registry))
        self.assertGreater(len(chunks), 2)
        self.assertIn("Agent: KIMI_MOONSHOT_AI", chunks[0])


class ConfigurableRegistryTests(unittest.TestCase):
    def _write_registry(self, agents):
        tmp = tempfile.NamedTemporaryFile(
            "w", suffix=".json", delete=False, encoding="utf-8")
        json.dump({"version": 2, "agents": agents}, tmp)
        tmp.close()
        self.addCleanup(os.unlink, tmp.name)
        return tmp.name

    def test_provider_model_change_keeps_logical_display_stable(self):
        path = self._write_registry({
            "mac-ai": {"display_name": "MCA", "provider": "local-mac", "model": "ornith-legacy"},
            "kimi": {"display_name": "KIMI_MOONSHOT_AI", "provider": "moonshot-ai", "model": "k2"},
        })
        registry = IdentityRegistry.load(path)
        self.assertEqual("MCA", registry.display_name("mac-ai"))
        self.assertEqual("ornith-legacy", registry.resolve("mac-ai").model)
        self.assertEqual("KIMI_MOONSHOT_AI", registry.display_name("kimi"))

    def test_fourth_agent_onboards_by_configuration_only(self):
        path = self._write_registry({
            "agent-four": {"display_name": "AGENT_FOUR", "provider": "synthetic"},
        })
        registry = IdentityRegistry.load(path)
        data, _ = normalize(valid("agent-four"))
        self.assertIn("Agent: AGENT_FOUR", render(data, registry=registry))

    def test_env_override_selects_central_registry(self):
        path = self._write_registry({"kimi": {"display_name": "KIMI_MOONSHOT_AI"}})
        previous = os.environ.get("AGENT_NOTIFICATIONS_IDENTITY_REGISTRY")
        os.environ["AGENT_NOTIFICATIONS_IDENTITY_REGISTRY"] = path
        self.addCleanup(self._restore_env, previous)
        registry = IdentityRegistry.load()
        self.assertEqual(path, registry.source)
        self.assertEqual("KIMI_MOONSHOT_AI", registry.display_name("kimi"))

    def _restore_env(self, previous):
        if previous is None:
            os.environ.pop("AGENT_NOTIFICATIONS_IDENTITY_REGISTRY", None)
        else:
            os.environ["AGENT_NOTIFICATIONS_IDENTITY_REGISTRY"] = previous

    def test_malformed_registries_fail_closed(self):
        bad_display = self._write_registry({"kimi": {"display_name": "not!valid!name"}})
        with self.assertRaises(RegistryError):
            IdentityRegistry.load(bad_display)
        bad_field = self._write_registry({"kimi": {"display_name": "OK", "evil": True}})
        with self.assertRaises(RegistryError):
            IdentityRegistry.load(bad_field)
        missing = os.path.join(tempfile.gettempdir(), "no-such-registry-333.json")
        with self.assertRaises(RegistryError):
            IdentityRegistry.load(missing)

    def test_duplicate_display_names_for_active_agents_rejected(self):
        path = self._write_registry({
            "mac-ai": {"display_name": "MCA"},
            "agent-four": {"display_name": "mca"},
        })
        with self.assertRaises(RegistryError):
            IdentityRegistry.load(path)

    def test_duplicate_display_names_may_be_shared_with_legacy_entries(self):
        path = self._write_registry({
            "mac-ai": {"display_name": "MCA"},
            "old-mac": {"display_name": "mca", "status": "legacy"},
        })
        registry = IdentityRegistry.load(path)
        self.assertEqual("MCA", registry.display_name("mac-ai"))


class AntiSpoofingTests(unittest.TestCase):
    def test_contract_rejects_caller_supplied_display_fields(self):
        for field in ("display_name", "agent_display", "agent_display_name"):
            data = valid()
            data[field] = "SPOOFED-LABEL"
            with self.assertRaises(ContractError):
                normalize(data)

    def test_render_ignores_injected_display_keys_on_raw_dicts(self):
        registry = IdentityRegistry.load()
        data = valid("codex")
        data["display_name"] = "SPOOFED-LABEL"
        text = render(data, registry=registry)
        self.assertIn("Agent: Codex", text)
        self.assertNotIn("SPOOFED-LABEL", text)

    def test_wrong_key_cannot_impersonate_another_agent(self):
        settings = Settings(
            enabled=True, gateway_token="gw", monitoring_token="mon",
            agent_keys={"kimi": "kimi-secret", "codex": "codex-secret"},
            owner_username="owner",
        )
        with self.assertRaises(AuthError):
            authenticate(settings, "gw", "codex", "Bearer kimi-secret")

    def test_unknown_key_is_rejected_entirely(self):
        settings = Settings(
            enabled=True, gateway_token="gw", monitoring_token="mon",
            agent_keys={"kimi": "kimi-secret"}, owner_username="owner",
        )
        with self.assertRaises(AuthError):
            authenticate(settings, "gw", "mystery", "Bearer mystery-secret")

    def test_default_registry_singleton_matches_packaged_file(self):
        registry = default_registry()
        self.assertEqual("KIMI_MOONSHOT_AI", registry.display_name("kimi"))
        self.assertEqual("MCA", registry.display_name("mac-ai"))
        self.assertEqual("Codex", registry.display_name("codex"))


class RenderingDeterminismTests(unittest.TestCase):
    """Regression evidence for in-flight/fragmented delivery safety (#333 review).

    The worker persists ``next_chunk_index`` and recomputes ``render()`` at
    every claim. Production pins the registry inside the immutable image and
    drains the outbox before upgrades, so rendering never drifts between
    chunks of one notification. These tests pin the determinism that makes
    that guarantee hold.
    """

    def _long_payload(self, agent="kimi"):
        data = valid(agent)
        data["full_result"] = "\n\n".join(f"Section {i}: " + "x" * 400 for i in range(40))
        data["delivery_format"] = "TEXT"
        normalized, _ = normalize(data)
        return normalized

    def test_rendering_is_deterministic_across_calls(self):
        registry = IdentityRegistry.load()
        payload = self._long_payload()
        first = render(payload, registry=registry)
        second = render(payload, registry=registry)
        self.assertEqual(first, second)

    def test_fragmentation_is_recomputed_identically_for_continuation(self):
        from agent_notifications.render import unsplit_message
        registry = IdentityRegistry.load()
        payload = self._long_payload()
        first_pass = split_message(render(payload, registry=registry))
        index = 2  # Simulate a worker restart after 2 delivered chunks.
        continuation = split_message(render(payload, registry=registry))
        self.assertEqual(first_pass, continuation)
        self.assertEqual(render(payload, registry=registry), unsplit_message(continuation))
        self.assertIn(f"[Part {index + 1}/{len(continuation)}]", continuation[index])

    def test_caption_and_message_display_stay_consistent(self):
        registry = IdentityRegistry.load()
        data, _ = normalize(valid("mac-ai"))
        data["report"] = {"name": "r.md", "content": "# report"}
        self.assertEqual("MCA", report_caption(data, registry).split(" · ")[1])
        self.assertIn("Agent: MCA", render(data, registry=registry))


if __name__ == "__main__":
    unittest.main()
