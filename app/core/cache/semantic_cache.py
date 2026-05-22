"""Semantic Cache: cache similar queries to save API calls.

Uses simple hash-based and keyword-based similarity to determine if a previous
answer can be reused for a new query.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)


class SemanticCache:
    """Simple semantic cache for LLM queries.

    Uses a combination of:
    1. Exact hash matching (for identical queries)
    2. Keyword overlap similarity (for similar queries)

    Cache hits return the previous answer immediately, saving API cost.
    """

    def __init__(self, storage_path: Optional[str] = None,
                 similarity_threshold: float = 0.8, max_entries: int = 1000,
                 ttl_seconds: int = 86400 * 7):  # 7 days default
        self.similarity_threshold = similarity_threshold
        self.max_entries = max_entries
        self.ttl_seconds = ttl_seconds
        self._entries: dict[str, dict[str, Any]] = {}
        self.storage_path = Path(storage_path) if storage_path else None

        if self.storage_path and self.storage_path.exists():
            self._load()

    def get(self, query: str, *, temperature: float = 0.0) -> Optional[str]:
        """Try to get a cached answer for the query.

        Only caches for low-temperature (deterministic) requests.
        """
        # Don't cache high-temperature responses
        if temperature > 0.3:
            return None

        # Exact match
        key = self._hash_key(query)
        if key in self._entries:
            entry = self._entries[key]
            if not self._is_expired(entry):
                logger.info(f"Cache hit (exact): {query[:60]}...")
                entry["hits"] = entry.get("hits", 0) + 1
                return entry["answer"]

        # Similarity match
        for cached_key, entry in self._entries.items():
            if self._is_expired(entry):
                continue
            similarity = self._compute_similarity(query, entry.get("query", ""))
            if similarity >= self.similarity_threshold:
                logger.info(f"Cache hit (similar, {similarity:.2f}): {query[:60]}...")
                entry["hits"] = entry.get("hits", 0) + 1
                return entry["answer"]

        return None

    def put(self, query: str, answer: str, *, metadata: Optional[dict] = None):
        """Cache an answer for a query."""
        key = self._hash_key(query)

        # Evict if over capacity
        if len(self._entries) >= self.max_entries:
            self._evict()

        self._entries[key] = {
            "query": query,
            "answer": answer,
            "timestamp": time.time(),
            "metadata": metadata or {},
            "hits": 0,
        }

        self._save_if_needed()

    def clear(self):
        """Clear all cache entries."""
        self._entries.clear()
        self._save_if_needed()

    def stats(self) -> dict:
        """Get cache statistics."""
        total_hits = sum(e.get("hits", 0) for e in self._entries.values())
        total_queries = total_hits + len(self._entries)
        hit_rate = total_hits / total_queries if total_queries > 0 else 0
        return {
            "entries": len(self._entries),
            "total_hits": total_hits,
            "hit_rate": f"{hit_rate:.1%}",
        }

    def _hash_key(self, query: str) -> str:
        """Generate a deterministic key for a query."""
        normalized = " ".join(query.lower().split())
        return hashlib.sha256(normalized.encode()).hexdigest()[:16]

    def _compute_similarity(self, q1: str, q2: str) -> float:
        """Compute keyword overlap similarity."""
        words1 = set(q1.lower().split())
        words2 = set(q2.lower().split())

        if not words1 or not words2:
            return 0.0

        # Jaccard similarity
        intersection = words1 & words2
        union = words1 | words2
        return len(intersection) / len(union)

    def _is_expired(self, entry: dict) -> bool:
        """Check if a cache entry has expired."""
        return (time.time() - entry.get("timestamp", 0)) > self.ttl_seconds

    def _evict(self):
        """Evict the least-used expired entries, then least-used overall."""
        # First remove expired
        expired = [k for k, v in self._entries.items() if self._is_expired(v)]
        for k in expired:
            del self._entries[k]

        # If still over capacity, remove least hit entries
        while len(self._entries) > self.max_entries:
            least_used = min(self._entries.keys(), key=lambda k: self._entries[k].get("hits", 0))
            del self._entries[least_used]

    def _save_if_needed(self):
        if self.storage_path:
            self._save()

    def _save(self):
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = {}
        for k, v in self._entries.items():
            data[k] = {
                "query": v["query"],
                "answer": v["answer"],
                "timestamp": v["timestamp"],
                "metadata": v.get("metadata", {}),
                "hits": v.get("hits", 0),
            }
        self.storage_path.write_text(json.dumps(data, ensure_ascii=False))

    def _load(self):
        try:
            data = json.loads(self.storage_path.read_text())
            self._entries = data
        except (json.JSONDecodeError, KeyError):
            pass
