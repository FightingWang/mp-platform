from datetime import datetime
from typing import Any, Dict, List, Optional
import hashlib
import json
import re

import requests
from fastapi import HTTPException

from core.config import cfg
from core.log import get_logger
from core.models.hot_topic import HotTopic

logger = get_logger(__name__)

DAILYHOT_SOURCES = {
    "weibo": "微博",
    "zhihu": "知乎",
    "baidu": "百度",
    "toutiao": "今日头条",
    "36kr": "36氪",
    "csdn": "CSDN",
    "juejin": "掘金",
}

TECH_SOURCES = {"csdn", "juejin"}
BUSINESS_SOURCES = {"36kr"}
RISK_KEYWORDS = [
    "博彩",
    "赌博",
    "色情",
    "诈骗",
    "血腥",
    "暴力",
    "自杀",
    "谣言",
    "涉政",
    "敏感",
]


def supported_hot_topic_sources() -> List[Dict[str, str]]:
    return [{"key": key, "label": label} for key, label in DAILYHOT_SOURCES.items()]


def _dailyhot_base_url() -> str:
    return str(cfg.get("hot_topic.dailyhot_base_url", "https://api-hot.imsyy.top") or "").strip().rstrip("/")


def _collect_timeout() -> int:
    try:
        return max(3, int(cfg.get("hot_topic.collect_timeout_seconds", 12) or 12))
    except Exception:
        return 12


def _hash_title(source: str, title: str) -> str:
    raw = f"{str(source or '').strip().lower()}:{re.sub(r'\\s+', '', str(title or '').strip().lower())}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _parse_heat(value: Any, index: int = 0) -> int:
    if isinstance(value, (int, float)):
        return max(0, int(value))
    text = str(value or "").strip().lower().replace(",", "")
    if not text:
        return max(0, 1000 - index)
    multiplier = 1
    if text.endswith("万"):
        multiplier = 10000
        text = text[:-1]
    elif text.endswith("w"):
        multiplier = 10000
        text = text[:-1]
    elif text.endswith("亿"):
        multiplier = 100000000
        text = text[:-1]
    match = re.search(r"\d+(?:\.\d+)?", text)
    if not match:
        return max(0, 1000 - index)
    try:
        return max(0, int(float(match.group(0)) * multiplier))
    except Exception:
        return max(0, 1000 - index)


def _extract_items(payload: Any) -> List[Dict[str, Any]]:
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ["data", "list", "items", "result"]:
        value = payload.get(key)
        if isinstance(value, list):
            return [x for x in value if isinstance(x, dict)]
        if isinstance(value, dict):
            nested = _extract_items(value)
            if nested:
                return nested
    return []


def _risk_reason(title: str) -> str:
    text = str(title or "").lower()
    hits = [kw for kw in RISK_KEYWORDS if kw.lower() in text]
    return "命中风险词: " + "、".join(hits) if hits else ""


def _match_category(source: str, title: str, categories: Optional[List[str]] = None) -> str:
    text = str(title or "").lower()
    category_names = [str(x or "").strip() for x in (categories or []) if str(x or "").strip()]
    for name in category_names:
        if name and name.lower() in text:
            return name
    if str(source or "").lower() in TECH_SOURCES:
        return "科技 AI"
    if str(source or "").lower() in BUSINESS_SOURCES:
        return "商业增长"
    if any(kw in text for kw in ["ai", "人工智能", "大模型", "机器人", "芯片", "技术", "程序员"]):
        return "科技 AI"
    if any(kw in text for kw in ["公司", "商业", "增长", "融资", "消费", "品牌", "创业"]):
        return "商业增长"
    if any(kw in text for kw in ["行业", "市场", "趋势", "政策", "报告"]):
        return "行业分析"
    return "社会热点"


def _writable_score(source: str, title: str, heat: int, status: str) -> int:
    if status != "active":
        return 0
    score = 35
    length = len(str(title or "").strip())
    if 8 <= length <= 38:
        score += 20
    elif length > 0:
        score += 10
    if heat >= 1000000:
        score += 25
    elif heat >= 100000:
        score += 20
    elif heat >= 10000:
        score += 15
    else:
        score += 8
    if str(source or "").lower() in {"36kr", "csdn", "juejin", "zhihu"}:
        score += 15
    if any(kw in str(title or "") for kw in ["为什么", "如何", "背后", "趋势", "变化", "方法"]):
        score += 10
    return max(0, min(100, score))


def serialize_hot_topic(row: HotTopic) -> Dict[str, Any]:
    return {
        "id": row.id,
        "source": row.source,
        "source_label": DAILYHOT_SOURCES.get(row.source, row.source),
        "title": row.title or "",
        "link": row.link or "",
        "heat": int(row.heat or 0),
        "category": row.category or "",
        "collected_at": row.collected_at.isoformat() if row.collected_at else None,
        "status": row.status or "",
        "writable_score": int(row.writable_score or 0),
        "risk_reason": row.risk_reason or "",
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def fetch_dailyhot_source(source: str, limit: int = 50) -> List[Dict[str, Any]]:
    source_key = str(source or "").strip().lower()
    if source_key not in DAILYHOT_SOURCES:
        raise HTTPException(status_code=400, detail=f"不支持的热点来源: {source}")
    url = f"{_dailyhot_base_url()}/{source_key}"
    resp = requests.get(url, timeout=_collect_timeout())
    resp.raise_for_status()
    payload = resp.json()
    rows = _extract_items(payload)
    results: List[Dict[str, Any]] = []
    for index, item in enumerate(rows[: max(1, int(limit or 50))]):
        title = str(item.get("title") or item.get("name") or item.get("word") or "").strip()
        if not title:
            continue
        link = str(
            item.get("url")
            or item.get("link")
            or item.get("mobileUrl")
            or item.get("mobile_url")
            or ""
        ).strip()
        heat = _parse_heat(item.get("hot") or item.get("heat") or item.get("score") or item.get("desc"), index=index)
        results.append({"source": source_key, "title": title, "link": link, "heat": heat, "raw": item})
    return results


def upsert_hot_topics(session, items: List[Dict[str, Any]], categories: Optional[List[str]] = None) -> Dict[str, Any]:
    now = datetime.now()
    created = 0
    updated = 0
    skipped = 0
    for item in items:
        source = str(item.get("source") or "").strip().lower()
        title = str(item.get("title") or "").strip()
        if not source or not title:
            skipped += 1
            continue
        title_hash = _hash_title(source, title)
        risk = _risk_reason(title)
        status = "risky" if risk else "active"
        category = _match_category(source, title, categories=categories)
        heat = _parse_heat(item.get("heat"))
        writable_score = _writable_score(source, title, heat, status)
        row = session.query(HotTopic).filter(HotTopic.title_hash == title_hash).first()
        if row:
            row.heat = max(int(row.heat or 0), heat)
            row.link = str(item.get("link") or row.link or "")[:1000]
            row.category = category or row.category
            row.status = status
            row.risk_reason = risk
            row.writable_score = writable_score
            row.raw_json = json.dumps(item.get("raw") or item, ensure_ascii=False)[:5000]
            row.collected_at = now
            row.updated_at = now
            updated += 1
            continue
        row = HotTopic(
            id=title_hash,
            source=source,
            title=title[:500],
            link=str(item.get("link") or "")[:1000],
            heat=heat,
            category=category,
            collected_at=now,
            status=status,
            title_hash=title_hash,
            writable_score=writable_score,
            risk_reason=risk,
            raw_json=json.dumps(item.get("raw") or item, ensure_ascii=False)[:5000],
            created_at=now,
            updated_at=now,
        )
        session.add(row)
        created += 1
    session.commit()
    return {"created": created, "updated": updated, "skipped": skipped, "total": created + updated}


def collect_hot_topics(session, sources: Optional[List[str]] = None, limit_per_source: int = 50) -> Dict[str, Any]:
    source_list = [str(x or "").strip().lower() for x in (sources or []) if str(x or "").strip()]
    if not source_list:
        source_list = list(DAILYHOT_SOURCES.keys())
    details = []
    all_items: List[Dict[str, Any]] = []
    for source in source_list:
        try:
            items = fetch_dailyhot_source(source, limit=limit_per_source)
            all_items.extend(items)
            details.append({"source": source, "ok": True, "count": len(items), "message": "ok"})
        except Exception as exc:
            details.append({"source": source, "ok": False, "count": 0, "message": str(exc)[:300]})
            logger.warning("collect hot topics failed source=%s err=%s", source, exc)
    summary = upsert_hot_topics(session, all_items)
    return {**summary, "sources": details}


def list_hot_topics(
    session,
    source: str = "",
    category: str = "",
    status: str = "active",
    sort: str = "heat",
    limit: int = 100,
) -> List[Dict[str, Any]]:
    query = session.query(HotTopic)
    if source:
        query = query.filter(HotTopic.source == str(source).strip().lower())
    if category:
        query = query.filter(HotTopic.category == str(category).strip())
    if status:
        query = query.filter(HotTopic.status == str(status).strip().lower())
    sort_key = str(sort or "heat").strip().lower()
    if sort_key == "writable":
        query = query.order_by(HotTopic.writable_score.desc(), HotTopic.heat.desc())
    elif sort_key == "time":
        query = query.order_by(HotTopic.collected_at.desc(), HotTopic.heat.desc())
    else:
        query = query.order_by(HotTopic.heat.desc(), HotTopic.writable_score.desc())
    rows = query.limit(max(1, min(int(limit or 100), 300))).all()
    return [serialize_hot_topic(row) for row in rows]


def hot_topic_categories(session) -> List[str]:
    rows = session.query(HotTopic.category).filter(HotTopic.category != "").distinct().all()
    return sorted([str(row[0]) for row in rows if str(row[0] or "").strip()])


def generate_hot_topic_angles(session, owner_id: str, topic_id: str, save_draft: bool = True) -> Dict[str, Any]:
    row = session.query(HotTopic).filter(HotTopic.id == str(topic_id or "").strip()).first()
    if not row:
        raise HTTPException(status_code=404, detail="热点不存在")
    if row.status != "active":
        raise HTTPException(status_code=400, detail=f"热点状态不可写: {row.status}")
    from core.ai_service import call_openai_compatible, get_or_create_profile, save_local_draft

    profile = get_or_create_profile(session, owner_id)
    system_prompt = "你是公众号选题策划，请把热点拆成适合原创公众号文章的选题角度。"
    user_prompt = (
        "请返回 JSON：{\"angles\":[{\"title\":\"\",\"angle\":\"\",\"value\":\"\",\"outline\":[\"\"]}]}\n"
        f"热点来源：{DAILYHOT_SOURCES.get(row.source, row.source)}\n"
        f"热点标题：{row.title}\n"
        f"热点链接：{row.link}\n"
        f"类目：{row.category}\n"
        f"热度：{row.heat}\n"
        "要求：避开风险内容，不直接复述热搜，给出可写成深度公众号文章的原创角度。"
    )
    raw = call_openai_compatible(profile, system_prompt, user_prompt)
    angles = _extract_angles(raw, fallback_title=row.title)
    draft = None
    if save_draft:
        content = _angles_to_markdown(row, angles)
        draft = save_local_draft(
            owner_id=owner_id,
            article_id=str(row.id or ""),
            title=f"热点选题角度：{row.title[:80]}",
            content=content,
            platform="wechat",
            mode="hot_topic_angle",
            metadata={
                "source": "hot_topic",
                "hot_topic_id": row.id,
                "hot_topic_source": row.source,
                "hot_topic_link": row.link,
                "category": row.category,
                "publish_allowed": False,
            },
        )
    return {"topic": serialize_hot_topic(row), "angles": angles, "draft": draft}


def _extract_angles(raw: str, fallback_title: str) -> List[Dict[str, Any]]:
    text = str(raw or "").strip()
    try:
        clean = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE).strip()
        clean = re.sub(r"\s*```$", "", clean).strip()
        payload = json.loads(clean)
    except Exception:
        payload = {}
    angles = payload.get("angles") if isinstance(payload, dict) else []
    result: List[Dict[str, Any]] = []
    if isinstance(angles, list):
        for item in angles[:5]:
            if isinstance(item, dict):
                result.append(
                    {
                        "title": str(item.get("title") or fallback_title).strip()[:200],
                        "angle": str(item.get("angle") or "").strip()[:500],
                        "value": str(item.get("value") or "").strip()[:500],
                        "outline": item.get("outline") if isinstance(item.get("outline"), list) else [],
                    }
                )
    if result:
        return result
    return [
        {
            "title": f"{fallback_title}背后的真实变化",
            "angle": "从热点现象切入，分析它对目标读者的具体影响。",
            "value": "帮助读者把热闹转化为判断和行动。",
            "outline": ["热点发生了什么", "为什么现在值得关注", "读者可以怎么应对"],
        }
    ]


def _angles_to_markdown(row: HotTopic, angles: List[Dict[str, Any]]) -> str:
    lines = [
        f"# 热点选题角度：{row.title}",
        "",
        f"- 来源：{DAILYHOT_SOURCES.get(row.source, row.source)}",
        f"- 热度：{int(row.heat or 0)}",
        f"- 类目：{row.category or '未分类'}",
        f"- 链接：{row.link or '-'}",
        "",
        "## 可写角度",
    ]
    for index, item in enumerate(angles, start=1):
        lines.extend(
            [
                "",
                f"### {index}. {item.get('title') or row.title}",
                "",
                f"- 切入角度：{item.get('angle') or ''}",
                f"- 读者价值：{item.get('value') or ''}",
            ]
        )
        outline = item.get("outline") if isinstance(item.get("outline"), list) else []
        if outline:
            lines.append("- 大纲：")
            lines.extend([f"  - {point}" for point in outline])
    lines.extend(["", "> 热点选题仅保存草稿，不允许直接自动发布。"])
    return "\n".join(lines)
