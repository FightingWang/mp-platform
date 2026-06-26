from .base import Base, Column, String, Integer, DateTime, Text


class ArticleGenerationTask(Base):
    from_attributes = True
    __tablename__ = "article_generation_task"

    id = Column(String(255), primary_key=True, index=True)
    owner_id = Column(String(50), index=True, nullable=False)
    article_id = Column(String(255), index=True, nullable=False)
    category_id = Column(String(255), index=True, default="")
    topic = Column(String(300), default="")
    title = Column(String(300), default="")
    status = Column(String(32), index=True, default="pending")
    current_step = Column(String(64), default="")
    quality_score = Column(Integer, default=0)
    optimization_suggestions = Column(Text, nullable=True)
    step_records_json = Column(Text, nullable=True)
    request_payload = Column(Text, nullable=True)
    markdown_content = Column(Text, nullable=True)
    html_content = Column(Text, nullable=True)
    result_json = Column(Text, nullable=True)
    local_draft_id = Column(String(255), default="")
    publish_task_id = Column(String(255), default="")
    wechat_sync_status = Column(String(32), default="not_requested")
    wechat_sync_message = Column(Text, nullable=True)
    created_at = Column(DateTime)
    updated_at = Column(DateTime)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
