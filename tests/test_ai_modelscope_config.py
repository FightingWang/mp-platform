from pathlib import Path
import unittest


class AIModelScopeConfigTestCase(unittest.TestCase):
    def test_modelscope_env_fallback_is_wired(self):
        root = Path(__file__).resolve().parents[1]
        ai_service = (root / "core" / "ai_service.py").read_text(encoding="utf-8")
        config_example = (root / "config.example.yaml").read_text(encoding="utf-8")
        compose = (root / "compose" / "docker-compose-postgresql.yaml").read_text(encoding="utf-8")

        for env_name in [
            "MODELSCOPE_API_TOKEN",
            "MODELSCOPE_BASE_URL",
            "MODELSCOPE_DEFAULT_MODEL",
            "MODELSCOPE_TIMEOUT_SECONDS",
            "MODELSCOPE_MAX_RETRY",
        ]:
            self.assertIn(env_name, ai_service)
            self.assertIn(env_name, config_example)
            self.assertIn(env_name, compose)

        self.assertIn("cfg.get(\"ai.modelscope.api_token\"", ai_service)
        self.assertIn("cfg.get(\"modelscope.api-token\"", ai_service)


if __name__ == "__main__":
    unittest.main()
