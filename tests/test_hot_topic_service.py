import ast
import unittest
from pathlib import Path


class HotTopicStaticContractTestCase(unittest.TestCase):
    def test_hot_topic_model_and_service_contract(self):
        root = Path(__file__).resolve().parents[1]
        model = (root / "core" / "models" / "hot_topic.py").read_text(encoding="utf-8")
        self.assertIn('__tablename__ = "hot_topic"', model)
        for field in [
            "source",
            "title",
            "link",
            "heat",
            "category",
            "collected_at",
            "status",
            "writable_score",
            "risk_reason",
        ]:
            self.assertIn(field, model)

        service = (root / "core" / "hot_topic_service.py").read_text(encoding="utf-8")
        for source in ["weibo", "zhihu", "baidu", "toutiao", "36kr", "csdn", "juejin"]:
            self.assertIn(f'"{source}"', service)
        for func in [
            "fetch_dailyhot_source",
            "collect_hot_topics",
            "upsert_hot_topics",
            "list_hot_topics",
            "generate_hot_topic_angles",
        ]:
            self.assertIn(f"def {func}", service)

    def test_api_job_and_frontend_routes_exist(self):
        root = Path(__file__).resolve().parents[1]
        for path in [
            "apis/hot_topic.py",
            "jobs/hot_topic.py",
            "web_ui/src/views/HotTopicPool.vue",
            "web_ui/src/api/hotTopics.ts",
        ]:
            self.assertTrue((root / path).exists(), path)

        api_tree = ast.parse((root / "apis" / "hot_topic.py").read_text(encoding="utf-8"))
        route_text = (root / "apis" / "hot_topic.py").read_text(encoding="utf-8")
        self.assertIn('prefix="/hot-topics"', route_text)
        self.assertIn('"/collect"', route_text)
        self.assertIn('"/{topic_id}/angles"', route_text)
        self.assertTrue(any(isinstance(node, ast.AsyncFunctionDef) for node in api_tree.body))

        web = (root / "web.py").read_text(encoding="utf-8")
        self.assertIn("hot_topic_router", web)
        jobs = (root / "jobs" / "mps.py").read_text(encoding="utf-8")
        self.assertIn("start_hot_topic_collector", jobs)


if __name__ == "__main__":
    unittest.main()
