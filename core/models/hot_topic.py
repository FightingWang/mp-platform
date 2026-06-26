from .base import Base, Column, String, Integer, DateTime, Text


class HotTopic(Base):
    from_attributes = True
    __tablename__ = "hot_topic"

    id = Column(String(255), primary_key=True, index=True)
    source = Column(String(50), index=True, nullable=False)
    title = Column(String(500), index=True, nullable=False)
    link = Column(String(1000), default="")
    heat = Column(Integer, default=0, index=True)
    category = Column(String(100), index=True, default="")
    collected_at = Column(DateTime, index=True)
    status = Column(String(32), index=True, default="active")
    title_hash = Column(String(64), index=True, default="")
    writable_score = Column(Integer, default=0, index=True)
    risk_reason = Column(Text, nullable=True)
    raw_json = Column(Text, nullable=True)
    created_at = Column(DateTime)
    updated_at = Column(DateTime)
