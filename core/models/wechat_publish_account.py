from sqlalchemy import UniqueConstraint

from .base import Base, Column, String, Integer, DateTime


class WechatPublishAccount(Base):
    __tablename__ = "wechat_publish_accounts"
    __table_args__ = (UniqueConstraint("owner_id", "app_id", name="uq_wechat_publish_account_owner_app"),)

    id = Column(String(255), primary_key=True, index=True)
    owner_id = Column(String(50), index=True, nullable=False)
    name = Column(String(100), nullable=False, default="")
    app_id = Column(String(128), nullable=False, default="")
    app_secret = Column(String(256), nullable=False, default="")
    is_default = Column(Integer, default=0)
    is_enabled = Column(Integer, default=1)
    created_at = Column(DateTime)
    updated_at = Column(DateTime)
