from .base import Base, Column, String, Integer, DateTime, Text


class ContentCategory(Base):
    from_attributes = True
    __tablename__ = "content_category"

    id = Column(String(255), primary_key=True, index=True)
    owner_id = Column(String(50), index=True, nullable=False)
    name = Column(String(100), index=True, nullable=False)
    description = Column(Text, nullable=True)
    target_audience = Column(Text, nullable=True)
    article_style = Column(String(100), default="")
    banned_topics = Column(Text, nullable=True)
    extra_prompt_rules = Column(Text, nullable=True)
    sort_order = Column(Integer, default=0)
    is_enabled = Column(Integer, default=1)
    created_at = Column(DateTime)
    updated_at = Column(DateTime)
