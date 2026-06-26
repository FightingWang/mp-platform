from typing import List

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from core.auth import get_current_user
from core.db import DB
from core.hot_topic_service import (
    collect_hot_topics,
    generate_hot_topic_angles,
    hot_topic_categories,
    list_hot_topics,
    supported_hot_topic_sources,
)
from .base import success_response

router = APIRouter(prefix="/hot-topics", tags=["热点选题"])


def _owner(current_user: dict) -> str:
    return str(current_user.get("username") or "").strip()


class HotTopicCollectRequest(BaseModel):
    sources: List[str] = Field(default_factory=list)
    limit_per_source: int = Field(default=50, ge=1, le=100)


@router.get("/meta", summary="热点筛选元信息")
async def hot_topic_meta(current_user: dict = Depends(get_current_user)):
    session = DB.get_session()
    return success_response(
        {
            "sources": supported_hot_topic_sources(),
            "categories": hot_topic_categories(session),
            "statuses": [
                {"key": "active", "label": "可写"},
                {"key": "risky", "label": "风险过滤"},
                {"key": "", "label": "全部"},
            ],
        }
    )


@router.get("", summary="热点选题池")
async def get_hot_topics(
    source: str = Query(default="", max_length=50),
    category: str = Query(default="", max_length=100),
    status: str = Query(default="active", max_length=32),
    sort: str = Query(default="heat", max_length=32),
    limit: int = Query(default=100, ge=1, le=300),
    current_user: dict = Depends(get_current_user),
):
    session = DB.get_session()
    return success_response(
        list_hot_topics(
            session=session,
            source=source,
            category=category,
            status=status,
            sort=sort,
            limit=limit,
        )
    )


@router.post("/collect", summary="手动采集热点")
async def collect_hot_topic_now(
    payload: HotTopicCollectRequest,
    current_user: dict = Depends(get_current_user),
):
    session = DB.get_session()
    result = collect_hot_topics(
        session=session,
        sources=payload.sources,
        limit_per_source=payload.limit_per_source,
    )
    return success_response(result, message="热点采集完成")


@router.post("/{topic_id}/angles", summary="生成热点选题角度")
async def create_hot_topic_angles(topic_id: str, current_user: dict = Depends(get_current_user)):
    session = DB.get_session()
    result = generate_hot_topic_angles(
        session=session,
        owner_id=_owner(current_user),
        topic_id=topic_id,
        save_draft=True,
    )
    return success_response(result, message="已生成选题角度并保存到草稿")
