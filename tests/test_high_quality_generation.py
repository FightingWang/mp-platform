import ast
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import core.models  # noqa: F401 - ensure model registration side effects
from core.ai_service import run_high_quality_generation
from core.models.ai_profile import AIProfile
from core.models.article_generation_task import ArticleGenerationTask
from core.models.base import Base
from core.models.content_category import ContentCategory


class _ArticleStub:
    id = "article-1"
    title = "企业内容增长的新问题"
    content = "这是一段关于内容团队、公众号增长和选题质量的素材。"
    description = ""


def _mock_ai_response(system_prompt, user_prompt):
    if "选题" in system_prompt:
        return '{"topics":[{"title":"内容团队真正缺的不是工具，而是选题质量闭环","angle":"质量闭环","value":"提升公众号内容产出稳定性","keywords":["内容","公众号"]}]}'
    if "提纲" in system_prompt:
        return '{"title":"内容团队真正缺的不是工具，而是选题质量闭环","hook":"从一次低效选题会说起","sections":[{"heading":"问题在哪里","points":["选题不稳定"]}],"takeaway":"先建闭环再谈提效"}'
    return "# 内容团队真正缺的不是工具\n\n这篇稿子太短，只有一个观点。"


def _mock_json_draft_response(system_prompt, user_prompt):
    if "选题" in system_prompt:
        return '{"topics":[{"title":"一线员工如何执行数据指令","angle":"门店反馈","value":"把指令变成动作","keywords":["数据","门店"]}]}'
    if "提纲" in system_prompt:
        return '{"title":"一线员工如何执行数据指令","hook":"从一次门店反馈说起","sections":[{"heading":"为什么指令会变形","points":["口径不清","反馈滞后"]}],"takeaway":"先把指令拆成动作"}'
    return '{"title":"一线员工如何执行数据指令","sections":[{"heading":"为什么指令会变形","points":["口径不清","反馈滞后"]}],"takeaway":"先把指令拆成动作"}'


class HighQualityGenerationTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="hq-generation-")
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        self.session = sessionmaker(bind=engine)()

    def tearDown(self):
        self.session.close()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_low_score_saves_task_and_draft_but_does_not_publish(self):
        with patch("core.ai_service.cfg.get", side_effect=lambda key, default=None: self.temp_dir if key == "ai.draft_dir" else default):
            with patch("core.ai_service.call_openai_compatible", side_effect=lambda profile, system, user: _mock_ai_response(system, user)):
                with patch("core.ai_service.publish_batch_to_wechat_draft") as publish_mock:
                    result = run_high_quality_generation(
                        session=self.session,
                        owner_id="tester",
                        article=_ArticleStub(),
                        category_name="公众号运营",
                        sync_to_wechat=True,
                        wechat_app_id="appid",
                        wechat_app_secret="secret",
                        min_quality_score=80,
                    )

        self.assertEqual(result["status"], "needs_refine")
        self.assertLess(result["quality_score"], 80)
        self.assertEqual(result["wechat_sync_status"], "skipped_low_score")
        self.assertEqual(result["publish_task_id"], "")
        self.assertTrue(result["local_draft_id"])
        self.assertIn("markdown_content", result)
        self.assertIn("html_content", result)
        self.assertTrue(result["markdown_content"].startswith("#"))
        self.assertIn("<h1", result["html_content"])
        publish_mock.assert_not_called()

        task = self.session.query(ArticleGenerationTask).filter_by(id=result["id"]).first()
        self.assertIsNotNone(task)
        self.assertTrue(task.markdown_content)
        self.assertTrue(task.html_content)
        step_names = [item["step"] for item in result["steps"]]
        for required in [
            "topic_candidates",
            "outline",
            "draft",
            "quality_score",
            "refine",
            "render_wechat_html",
            "local_draft",
            "wechat_sync",
        ]:
            self.assertIn(required, step_names)

        self.assertEqual(self.session.query(AIProfile).count(), 1)
        self.assertEqual(self.session.query(ContentCategory).count(), 1)

    def test_json_draft_is_converted_to_visible_markdown_and_html(self):
        with patch("core.ai_service.cfg.get", side_effect=lambda key, default=None: self.temp_dir if key == "ai.draft_dir" else default):
            with patch("core.ai_service.call_openai_compatible", side_effect=lambda profile, system, user: _mock_json_draft_response(system, user)):
                result = run_high_quality_generation(
                    session=self.session,
                    owner_id="tester",
                    article=_ArticleStub(),
                    category_name="公众号运营",
                    sync_to_wechat=False,
                    min_quality_score=80,
                )

        self.assertTrue(result["markdown_content"].startswith("#"))
        self.assertIn("## 为什么指令会变形", result["markdown_content"])
        self.assertIn("<h1", result["html_content"])
        self.assertIn("<h2", result["html_content"])

    def test_models_registered_and_legacy_article_actions_unchanged(self):
        root = Path(__file__).resolve().parents[1]
        models_init = (root / "core" / "models" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("ContentCategory", models_init)
        self.assertIn("ArticleGenerationTask", models_init)

        tree = ast.parse((root / "apis" / "ai.py").read_text(encoding="utf-8"))
        legacy = {"analyze": "analyze", "create": "create", "rewrite": "rewrite"}
        for func_name, mode in legacy.items():
            node = next(item for item in tree.body if isinstance(item, ast.AsyncFunctionDef) and item.name == func_name)
            calls = [
                call for call in ast.walk(node)
                if isinstance(call, ast.Call)
                and isinstance(call.func, ast.Name)
                and call.func.id == "_submit_compose_task"
            ]
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0].args[0].value, mode)


if __name__ == "__main__":
    unittest.main()
