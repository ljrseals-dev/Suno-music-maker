import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from suno_music_maker.adapters import AdapterSpec, Readiness, assess_adapter
from suno_music_maker.model_registry import load_registry, verify_model_file
from suno_music_maker.toolchains import discover_toolchains

class ToolchainTests(unittest.TestCase):
    def test_discovery_is_local_and_reports_no_network(self):
        report = discover_toolchains(executable_names=[], module_names=[])
        self.assertFalse(report["network_accessed"])
        self.assertTrue(report["python"]["supported"])
        self.assertTrue(report["capabilities"]["core_project_and_prompt"])

    def test_adapter_is_disabled_until_evidence_gates_pass(self):
        result = assess_adapter(AdapterSpec("voice", "0.1", ("practice",), "unknown"))
        self.assertEqual(result.readiness, Readiness.DISCOVERED)
        self.assertFalse(result.enabled)
        missing = assess_adapter(AdapterSpec("audio", "0.1", ("dsp",), "approved", ("scipy",)), installed_dependencies=set())
        self.assertEqual(missing.readiness, Readiness.DEPENDENCY_MISSING)

    def test_adapter_model_hash_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            model = Path(temp) / "weights.bin"
            model.write_bytes(b"not a model")
            spec = AdapterSpec("model", "0.1", ("inference",), "approved",
                               model_path=str(model), expected_sha256="0" * 64)
            result = assess_adapter(spec)
            self.assertEqual(result.readiness, Readiness.HASH_MISMATCH)
            self.assertFalse(result.enabled)

    def test_registry_and_hash_verification_without_loading(self):
        with tempfile.TemporaryDirectory() as temp:
            registry_path = Path(temp) / "registry.json"
            model_path = Path(temp) / "weights.bin"
            model_path.write_bytes(b"fixture")
            digest = hashlib.sha256(b"fixture").hexdigest()
            registry_path.write_text(json.dumps({
                "schema": "suno-music-maker.model-registry.v1",
                "models": [{"model_id": "fixture", "expected_sha256": digest}]
            }))
            registry = load_registry(registry_path)
            result = verify_model_file(registry, "fixture", model_path)
            self.assertTrue(result["verified"])
            self.assertFalse(result["load_performed"])

    def test_registry_rejects_duplicate_ids(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "registry.json"
            entry = {"model_id": "dup"}
            path.write_text(json.dumps({"schema": "suno-music-maker.model-registry.v1", "models": [entry, entry]}))
            with self.assertRaises(ValueError):
                load_registry(path)

if __name__ == "__main__":
    unittest.main()
