import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _tree(path: str) -> ast.Module:
    return ast.parse((ROOT / path).read_text(encoding="utf-8"))


def _class_fields(tree: ast.Module, class_name: str):
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == class_name)
    fields = set()
    for node in cls.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            fields.add(node.target.id)
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    fields.add(target.id)
    return fields


class WechatPublishAccountContractTestCase(unittest.TestCase):
    def test_model_should_define_publish_account_contract(self):
        fields = _class_fields(_tree("core/models/wechat_publish_account.py"), "WechatPublishAccount")
        for name in [
            "id",
            "owner_id",
            "name",
            "app_id",
            "app_secret",
            "is_default",
            "is_enabled",
            "created_at",
            "updated_at",
        ]:
            self.assertIn(name, fields)

    def test_ai_payloads_should_accept_target_account_aliases(self):
        tree = _tree("apis/ai.py")
        publish_fields = _class_fields(tree, "DraftPublishRequest")
        sync_fields = _class_fields(tree, "DraftSyncRequest")
        self.assertIn("wechat_account_id", publish_fields)
        self.assertIn("target_wechat_account_id", publish_fields)
        self.assertIn("wechat_account_id", sync_fields)
        self.assertIn("target_wechat_account_id", sync_fields)

        source = (ROOT / "apis" / "ai.py").read_text(encoding="utf-8")
        self.assertIn("resolve_wechat_publish_credentials", source)
        self.assertIn("payload.wechat_account_id or payload.target_wechat_account_id", source)

    def test_message_task_and_jobs_should_use_target_account(self):
        task_fields = _class_fields(_tree("apis/message_task.py"), "MessageTaskCreate")
        self.assertIn("wechat_account_id", task_fields)
        self.assertIn("target_wechat_account_id", task_fields)
        self.assertIn("auto_compose_wechat_account_id", task_fields)

        job_source = (ROOT / "jobs" / "mps.py").read_text(encoding="utf-8")
        self.assertIn("resolve_wechat_publish_credentials", job_source)
        self.assertIn("auto_compose_wechat_account_id", job_source)
        self.assertIn("_submit_wechat_freepublish", job_source)


if __name__ == "__main__":
    unittest.main()
