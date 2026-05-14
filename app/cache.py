"""
Redis Cache — Cache-Aside Pattern
Automatically falls back to None if Redis is unavailable (graceful degradation).
"""
import json
import redis
from typing import Optional, Any
from app.logger import logger

# Connection — connects lazily, won't crash if Redis is down
_client: Optional[redis.Redis] = None


def get_redis() -> Optional[redis.Redis]:
    global _client
    if _client is None:
        try:
            _client = redis.Redis(host="localhost", port=6379, db=0, decode_responses=True, socket_connect_timeout=1)
            _client.ping()
            logger.info("Redis connected successfully")
        except Exception as e:
            logger.warning(f"Redis unavailable — caching disabled: {e}")
            _client = None
    return _client


# ── TTL constants (seconds) ───────────────────────────────────────────────────
TTL_EXAMS_LIST   = 300   # 5 min
TTL_EXAM_DETAIL  = 600   # 10 min
TTL_RESULTS_LIST = 120   # 2 min
TTL_ANALYTICS    = 180   # 3 min
TTL_USERS_LIST   = 300   # 5 min


# ── Generic helpers ───────────────────────────────────────────────────────────

def cache_get(key: str) -> Optional[Any]:
    """Read from cache. Returns None on miss or Redis error."""
    r = get_redis()
    if r is None:
        return None
    try:
        val = r.get(key)
        if val:
            logger.debug(f"Cache HIT: {key}")
            return json.loads(val)
        logger.debug(f"Cache MISS: {key}")
        return None
    except Exception as e:
        logger.warning(f"Cache GET error [{key}]: {e}")
        return None


def cache_set(key: str, value: Any, ttl: int = 300) -> None:
    """Write to cache. Silent on error."""
    r = get_redis()
    if r is None:
        return
    try:
        r.setex(key, ttl, json.dumps(value, default=str))
        logger.debug(f"Cache SET: {key} (TTL={ttl}s)")
    except Exception as e:
        logger.warning(f"Cache SET error [{key}]: {e}")


def cache_delete(*keys: str) -> None:
    """Invalidate one or more cache keys."""
    r = get_redis()
    if r is None:
        return
    try:
        r.delete(*keys)
        logger.debug(f"Cache INVALIDATED: {keys}")
    except Exception as e:
        logger.warning(f"Cache DELETE error {keys}: {e}")


def cache_delete_pattern(pattern: str) -> None:
    """Delete all keys matching a pattern (e.g. 'exam:*')."""
    r = get_redis()
    if r is None:
        return
    try:
        keys = r.keys(pattern)
        if keys:
            r.delete(*keys)
            logger.debug(f"Cache INVALIDATED pattern '{pattern}': {len(keys)} keys")
    except Exception as e:
        logger.warning(f"Cache pattern delete error [{pattern}]: {e}")


# ── Named key builders ────────────────────────────────────────────────────────

def key_exams_list()            -> str: return "exams:all"
def key_exam_detail(eid: int)   -> str: return f"exam:{eid}"
def key_exam_questions(eid:int) -> str: return f"exam:{eid}:questions"
def key_results_all()           -> str: return "results:all"
def key_analytics(eid: int)     -> str: return f"analytics:{eid}"
def key_users_list()            -> str: return "users:all"
