"""
Cache utilities for the Web Doc Resolver.
"""

import hashlib
import json
import logging
import os
import sqlite3
import threading
import time
from typing import Any

from scripts.constants import CACHE_DIR, TIERED_TTL

logger = logging.getLogger(__name__)

_cache = None
_cache_lock = threading.RLock()


class SQLiteCache:
    """Small JSON-backed key/value cache with per-entry expiry.

    The resolver previously used ``diskcache``, which serializes values with
    pickle. Reading a cache directory that an attacker can write to therefore
    allowed arbitrary code execution (PYSEC-2026-2447). JSON keeps the cache
    data-only while preserving the ``get``/``set``/``delete``/``len`` interface
    the resolver needs.
    """

    def __init__(self, directory: str):
        os.makedirs(directory, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(
            os.path.join(directory, "cache.sqlite3"),
            check_same_thread=False,
        )
        with self._lock:
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS cache ("
                "key TEXT PRIMARY KEY, "
                "value TEXT NOT NULL, "
                "expires_at REAL"
                ")"
            )
            self._conn.commit()

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            row = self._conn.execute(
                "SELECT value, expires_at FROM cache WHERE key = ?",
                (key,),
            ).fetchone()
            if row is None:
                return default
            value, expires_at = row
            if expires_at is not None and expires_at <= time.time():
                self._conn.execute("DELETE FROM cache WHERE key = ?", (key,))
                self._conn.commit()
                return default
        return json.loads(value)

    def set(self, key: str, value: Any, expire: float | None = None) -> None:
        expires_at = None if expire is None else time.time() + expire
        payload = json.dumps(value, default=str)
        with self._lock:
            self._conn.execute(
                "INSERT INTO cache (key, value, expires_at) VALUES (?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET "
                "value = excluded.value, expires_at = excluded.expires_at",
                (key, payload, expires_at),
            )
            self._conn.commit()

    def delete(self, key: str) -> bool:
        with self._lock:
            cursor = self._conn.execute("DELETE FROM cache WHERE key = ?", (key,))
            self._conn.commit()
            return cursor.rowcount > 0

    def clear(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM cache")
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def __len__(self) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) FROM cache WHERE expires_at IS NULL OR expires_at > ?",
                (time.time(),),
            ).fetchone()
        return int(row[0])

    def __enter__(self) -> "SQLiteCache":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()


def _cache_key(input_str: str, source: str) -> str:
    from scripts.utils.urls import is_url, normalize_query, normalize_url

    # Use normalized input for cache key
    if is_url(input_str):
        normalized = normalize_url(input_str)
    else:
        normalized = normalize_query(input_str)

    hash_input = f"{source}:{normalized}"
    return hashlib.sha256(hash_input.encode()).hexdigest()


def _get_cache_proxy():
    import scripts.resolve

    if hasattr(scripts.resolve, "_cache") and scripts.resolve._cache is not None:
        return scripts.resolve._cache
    return _cache


def get_cache() -> SQLiteCache | None:
    try:
        return SQLiteCache(CACHE_DIR)
    except Exception:
        logger.debug("Failed to initialize cache", exc_info=True)
        return None


def _get_cache():
    global _cache
    with _cache_lock:
        _cache = _get_cache_proxy()
        if _cache is None:
            _cache = get_cache()
    return _cache


def _l1_clear():
    """Reset _cache to None; lazy re-init on next access (test only).

    Set _cache = None rather than calling _cache.clear() so on-disk cached
    entries are preserved across test runs while still forcing fresh
    initialization on the next _get_cache() call.
    """
    global _cache
    with _cache_lock:
        _cache = None


def get_ttl(provider: str, config: dict | None = None) -> int:
    """Get the TTL for a given provider from config or defaults."""
    from scripts.utils import get_config_data

    # Normalize provider name for alias support
    provider_key = provider
    if provider in ("exa_mcp", "exa"):
        provider_key = "exa"
    elif provider in ("mistral_browser", "mistral_websearch"):
        provider_key = "mistral"

    # Use provided config or load from file
    cfg = config if config is not None else get_config_data()

    # Environment variable override takes precedence over file-based config
    env_key = f"DO_WDR_CACHE_TTL_{provider_key.upper()}"
    if env_key in os.environ:
        try:
            return int(os.environ[env_key])
        except ValueError:
            pass

    if cfg:
        # Try to get from nested config.toml style
        ttl_cfg = cfg.get("cache", {}).get("ttl", {})
        if provider_key in ttl_cfg:
            return int(ttl_cfg[provider_key])
        if "default" in ttl_cfg:
            return int(ttl_cfg["default"])

    return TIERED_TTL.get(provider_key, TIERED_TTL.get("default", 3600))


def _get_from_cache(input_str: str, source: str) -> dict[str, Any] | None:
    from scripts.utils import _get_cache

    with _cache_lock:
        cache = _get_cache()
    if cache is None:
        return None
    with _cache_lock:
        result = cache.get(_cache_key(input_str, source))
    if result is None:
        return None
    return dict(result)


def _save_to_cache(input_str: str, source: str, result: dict[str, Any], ttl: int | None = None):
    from scripts.utils import _get_cache

    with _cache_lock:
        cache = _get_cache()
    if cache is None:
        return

    if ttl is None:
        ttl = get_ttl(source)

    with _cache_lock:
        cache.set(_cache_key(input_str, source), result, expire=ttl)
