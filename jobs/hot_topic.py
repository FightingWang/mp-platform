import time
from threading import Thread

from core.config import cfg
from core.db import DB
from core.hot_topic_service import collect_hot_topics
from core.log import get_logger

logger = get_logger(__name__)


def run_hot_topic_collect_once():
    session = DB.get_session()
    try:
        result = collect_hot_topics(session=session)
        logger.info("热点采集完成: %s", result)
        return result
    finally:
        try:
            session.close()
        except Exception:
            pass


def _collector_loop():
    try:
        interval = int(cfg.get("hot_topic.collect_interval_seconds", 3600) or 3600)
    except Exception:
        interval = 3600
    interval = max(300, interval)
    while True:
        try:
            run_hot_topic_collect_once()
        except Exception:
            logger.exception("热点采集任务异常")
        time.sleep(interval)


def start_hot_topic_collector():
    t = Thread(target=_collector_loop, daemon=True)
    t.start()
    return t
