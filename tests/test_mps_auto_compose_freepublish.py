import ast
import unittest
from pathlib import Path


class MpsAutoComposeFreepublishTestCase(unittest.TestCase):
    def test_submit_wechat_freepublish_uses_service_contract(self):
        root = Path(__file__).resolve().parents[1]
        tree = ast.parse((root / "jobs" / "mps.py").read_text(encoding="utf-8"))

        helper = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "_submit_wechat_freepublish"
        )
        imports = [
            alias.name
            for node in ast.walk(helper)
            if isinstance(node, ast.ImportFrom) and node.module == "core.wechat_draft_service"
            for alias in node.names
        ]
        service_calls = [
            node for node in ast.walk(helper)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "WeChatDraftService"
        ]
        freepublish_calls = [
            node for node in ast.walk(helper)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "freepublish_submit"
        ]

        self.assertIn("WeChatDraftService", imports)
        self.assertEqual(len(service_calls), 1)
        self.assertEqual(len(service_calls[0].args), 3)
        self.assertEqual(len(freepublish_calls), 1)
        self.assertEqual(len(freepublish_calls[0].args), 1)


if __name__ == "__main__":
    unittest.main()
