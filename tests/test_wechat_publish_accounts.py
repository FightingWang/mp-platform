import os
import unittest
import uuid
from datetime import datetime
from unittest.mock import patch

from core.ai_service import _draft_file, save_local_draft
from core.db import DB
from core.models.article import Article
from core.models.base import DATA_STATUS
from core.models.message_task import MessageTask
from core.models.user import User
from core.models.wechat_publish_account import WechatPublishAccount
from core.wechat_publish_account_service import (
    create_wechat_publish_account,
    list_wechat_publish_accounts,
    resolve_wechat_publish_credentials,
    update_wechat_publish_account,
)


class WechatPublishAccountTestCase(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        DB.create_tables()
        self.owner = f"wp_{uuid.uuid4().hex[:8]}"
        self.other_owner = f"wp_other_{uuid.uuid4().hex[:8]}"
        self._owners = {self.owner, self.other_owner}

    def tearDown(self):
        session = DB.get_session()
        try:
            for owner in self._owners:
                session.query(WechatPublishAccount).filter(WechatPublishAccount.owner_id == owner).delete()
                session.query(MessageTask).filter(MessageTask.owner_id == owner).delete()
                session.query(Article).filter(Article.owner_id == owner).delete()
                session.query(User).filter(User.username == owner).delete()
                path = _draft_file(owner)
                if os.path.exists(path):
                    os.remove(path)
            session.commit()
        finally:
            session.close()

    def _create_user(self, owner_id: str):
        session = DB.get_session()
        try:
            user = User(
                id=str(uuid.uuid4()),
                username=owner_id,
                phone=f"{owner_id[:18]}",
                password_hash="hashed",
                is_active=True,
                role="user",
                permissions="[]",
                email=f"{owner_id}@example.com",
                created_at=datetime.now(),
                updated_at=datetime.now(),
            )
            session.add(user)
            session.commit()
            return user
        finally:
            session.close()

    def _create_account(self, owner_id: str, app_id: str, secret: str, **kwargs):
        session = DB.get_session()
        try:
            return create_wechat_publish_account(
                session=session,
                owner_id=owner_id,
                name=kwargs.pop("name", app_id),
                app_id=app_id,
                app_secret=secret,
                **kwargs,
            )
        finally:
            session.close()

    def test_default_account_should_be_unique_per_owner(self):
        session = DB.get_session()
        try:
            first = create_wechat_publish_account(
                session=session,
                owner_id=self.owner,
                name="first",
                app_id="wx_first",
                app_secret="sec_first",
            )
            second = create_wechat_publish_account(
                session=session,
                owner_id=self.owner,
                name="second",
                app_id="wx_second",
                app_secret="sec_second",
                is_default=True,
            )
            rows = list_wechat_publish_accounts(session, self.owner)
            defaults = [item for item in rows if int(item.is_default or 0) == 1]
            self.assertEqual([item.id for item in defaults], [second.id])
            session.refresh(first)
            self.assertEqual(int(first.is_default or 0), 0)

            credential = resolve_wechat_publish_credentials(session, self.owner)
            self.assertTrue(credential.ok())
            self.assertEqual(credential.source, "account_default")
            self.assertEqual(credential.app_id, "wx_second")
            self.assertEqual(credential.app_secret, "sec_second")
        finally:
            session.close()

    def test_disabled_and_cross_owner_accounts_should_not_resolve(self):
        enabled = self._create_account(self.owner, "wx_owner", "sec_owner")
        disabled = self._create_account(
            self.owner,
            "wx_disabled",
            "sec_disabled",
            is_enabled=False,
        )
        other = self._create_account(self.other_owner, "wx_other", "sec_other")

        session = DB.get_session()
        try:
            disabled_credential = resolve_wechat_publish_credentials(
                session=session,
                owner_id=self.owner,
                account_id=disabled.id,
            )
            self.assertFalse(disabled_credential.ok())
            self.assertEqual(disabled_credential.source, "account_disabled")

            cross_owner = resolve_wechat_publish_credentials(
                session=session,
                owner_id=self.owner,
                account_id=other.id,
            )
            self.assertFalse(cross_owner.ok())
            self.assertEqual(cross_owner.source, "account_missing")

            ok_credential = resolve_wechat_publish_credentials(
                session=session,
                owner_id=self.owner,
                account_id=enabled.id,
            )
            self.assertEqual(ok_credential.app_id, "wx_owner")
        finally:
            session.close()

    async def test_sync_draft_should_use_selected_account_credentials(self):
        from apis.ai import DraftSyncRequest, sync_draft

        self._create_user(self.owner)
        account = self._create_account(self.owner, "wx_sync", "sec_sync")
        draft = save_local_draft(
            owner_id=self.owner,
            article_id="article-sync",
            title="sync-title",
            content="sync-content",
        )

        with patch("apis.ai.validate_ai_action", return_value=(True, "", {})), patch(
            "apis.ai.publish_batch_to_wechat_draft",
            return_value=(True, "ok", {"media_id": "media-sync"}),
        ) as publish_mock:
            result = await sync_draft(
                draft["id"],
                DraftSyncRequest(wechat_account_id=account.id),
                current_user={"username": self.owner, "role": "user"},
            )

        self.assertEqual(result.get("code"), 0)
        kwargs = publish_mock.call_args.kwargs
        self.assertEqual(kwargs["wechat_app_id"], "wx_sync")
        self.assertEqual(kwargs["wechat_app_secret"], "sec_sync")

    async def test_publish_draft_should_use_selected_account_credentials(self):
        from apis.ai import DraftPublishRequest, publish_draft

        self._create_user(self.owner)
        account = self._create_account(self.owner, "wx_publish", "sec_publish")
        article_id = f"article_{uuid.uuid4().hex[:8]}"
        session = DB.get_session()
        try:
            session.add(
                Article(
                    id=article_id,
                    owner_id=self.owner,
                    mp_id="mp-1",
                    title="publish-title",
                    content="article-content",
                    status=DATA_STATUS.ACTIVE,
                    created_at=datetime.now(),
                    updated_at=datetime.now(),
                )
            )
            session.commit()
        finally:
            session.close()

        with patch("apis.ai.validate_ai_action", return_value=(True, "", {})), patch(
            "apis.ai.publish_batch_to_wechat_draft",
            return_value=(True, "ok", {"media_id": "media-publish"}),
        ) as publish_mock:
            result = await publish_draft(
                article_id,
                DraftPublishRequest(
                    content="publish-content",
                    wechat_account_id=account.id,
                ),
                current_user={"username": self.owner, "role": "user"},
            )

        self.assertEqual(result.get("code"), 0)
        kwargs = publish_mock.call_args.kwargs
        self.assertEqual(kwargs["wechat_app_id"], "wx_publish")
        self.assertEqual(kwargs["wechat_app_secret"], "sec_publish")

    async def test_message_task_should_persist_wechat_account_field(self):
        from apis.message_task import MessageTaskCreate, create_message_task, update_message_task

        account = self._create_account(self.owner, "wx_task", "sec_task")
        payload = MessageTaskCreate(
            message_template="template",
            web_hook_url="https://example.com/hook",
            mps_id="[]",
            name="task",
            message_type=1,
            cron_exp="* * * * *",
            auto_compose_sync_enabled=1,
            wechat_publish_account_id=account.id,
            status=0,
        )
        result = await create_message_task(payload, current_user={"username": self.owner, "role": "user"})
        self.assertEqual(result.get("code"), 0)
        task_id = result["data"].id

        session = DB.get_session()
        try:
            row = session.query(MessageTask).filter(MessageTask.id == task_id).first()
            self.assertEqual(row.auto_compose_wechat_account_id, account.id)
            self.assertEqual(row.wechat_publish_account_id, account.id)
        finally:
            session.close()

        next_account = self._create_account(self.owner, "wx_task_next", "sec_task_next", is_default=True)
        payload.auto_compose_wechat_account_id = next_account.id
        payload.wechat_publish_account_id = ""
        update_result = await update_message_task(
            task_id,
            payload,
            current_user={"username": self.owner, "role": "user"},
        )
        self.assertEqual(update_result.get("code"), 0)

        session = DB.get_session()
        try:
            row = session.query(MessageTask).filter(MessageTask.id == task_id).first()
            self.assertEqual(row.auto_compose_wechat_account_id, next_account.id)
        finally:
            session.close()

    def test_jobs_auto_compose_reads_message_task_account_field(self):
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        with open(os.path.join(root, "jobs", "mps.py"), encoding="utf-8") as f:
            source = f.read()
        self.assertIn("resolve_wechat_publish_credentials", source)
        self.assertIn("auto_compose_wechat_account_id", source)


if __name__ == "__main__":
    unittest.main()
