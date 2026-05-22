"""Five-Layer Memory System (MemGPT/Letta/Mem0/Zep style).

Layers:
1. Working Memory    - Current conversation context, LRU sliding window
2. Episodic Memory   - Historical conversation episodes, time-indexed
3. Semantic Memory   - Extracted user/world facts, vector-stored + deduplicated
4. Procedural Memory - Learned SOPs for task types, persisted as Skills
5. Reflective Memory - Periodic self-summarization of the above layers
"""
from __future__ import annotations

import json
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class MemoryEntry:
    """Base memory entry."""
    content: str
    timestamp: float = field(default_factory=time.time)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Episode(MemoryEntry):
    """A conversational episode (turn pair or multi-turn segment)."""
    session_id: str = ""
    query: str = ""
    response: str = ""
    tags: list[str] = field(default_factory=list)


@dataclass
class Fact(MemoryEntry):
    """A semantic fact about the user or the world."""
    entity: str = ""       # e.g. "user", "coffee", "project"
    relation: str = ""     # e.g. "prefers", "located_at", "depends_on"
    value: str = ""
    confidence: float = 1.0


@dataclass
class Skill(MemoryEntry):
    """A procedural skill / SOP learned from successful trajectories."""
    trigger: str = ""      # When to use this skill
    steps: list[str] = field(default_factory=list)
    success_count: int = 0
    tools_used: list[str] = field(default_factory=list)


@dataclass
class Reflection(MemoryEntry):
    """A periodic self-summarization / insight."""
    source_layers: list[str] = field(default_factory=list)
    insights: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Layer implementations
# ---------------------------------------------------------------------------

class WorkingMemory:
    """LRU sliding window for the current conversation."""

    def __init__(self, max_turns: int = 20, max_tokens: int = 8000):
        self.max_turns = max_turns
        self.max_tokens = max_tokens
        self._buffer: OrderedDict[str, str] = OrderedDict()
        self._token_count = 0

    def add(self, role: str, content: str):
        """Add a message to the working memory."""
        key = f"{role}_{len(self._buffer)}"
        self._buffer[key] = content
        self._token_count += len(content) // 4  # rough token estimate

        # Evict oldest if over limits
        while (len(self._buffer) > self.max_turns or
               self._token_count > self.max_tokens) and self._buffer:
            _, oldest = self._buffer.popitem(last=False)
            self._token_count -= len(oldest) // 4

    def get_context(self) -> str:
        """Return the full working memory as a string."""
        parts = []
        for key, content in self._buffer.items():
            role = key.rsplit("_", 1)[0]
            parts.append(f"{role}: {content}")
        return "\n".join(parts)

    def clear(self):
        self._buffer.clear()
        self._token_count = 0

    def to_dict(self) -> dict:
        return {"type": "working", "turns": len(self._buffer), "tokens": self._token_count}


class EpisodicMemory:
    """Time-indexed historical conversation episodes."""

    def __init__(self, storage_path: Optional[str] = None):
        self._episodes: list[Episode] = []
        self.storage_path = Path(storage_path) if storage_path else None
        if self.storage_path and self.storage_path.exists():
            self._load()

    def add_episode(self, session_id: str, query: str, response: str,
                    tags: Optional[list[str]] = None, metadata: Optional[dict] = None):
        """Store a conversation episode."""
        episode = Episode(
            content=f"Q: {query}\nA: {response}",
            session_id=session_id,
            query=query,
            response=response,
            tags=tags or [],
            metadata=metadata or {},
        )
        self._episodes.append(episode)
        self._save_if_needed()

    def search(self, query: str, k: int = 5, time_range: Optional[tuple] = None) -> list[Episode]:
        """Search episodes by keyword and optional time range."""
        results = self._episodes
        if time_range:
            start, end = time_range
            results = [e for e in results if start <= e.timestamp <= end]
        # Simple keyword scoring
        scored = []
        query_words = set(query.lower().split())
        for ep in results:
            text = ep.content.lower()
            score = sum(1 for w in query_words if w in text)
            if score > 0:
                scored.append((score, ep))
        scored.sort(key=lambda x: -x[0])
        return [ep for _, ep in scored[:k]]

    def get_recent(self, k: int = 10) -> list[Episode]:
        return self._episodes[-k:]

    def _save_if_needed(self):
        if self.storage_path:
            self._save()

    def _save(self):
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = []
        for ep in self._episodes:
            data.append({
                "content": ep.content,
                "timestamp": ep.timestamp,
                "session_id": ep.session_id,
                "query": ep.query,
                "response": ep.response,
                "tags": ep.tags,
                "metadata": ep.metadata,
            })
        self.storage_path.write_text(json.dumps(data, ensure_ascii=False))

    def _load(self):
        try:
            data = json.loads(self.storage_path.read_text())
            for item in data:
                self._episodes.append(Episode(**item))
        except (json.JSONDecodeError, KeyError):
            pass

    def count(self) -> int:
        return len(self._episodes)


class SemanticMemory:
    """Fact-based memory with simple vector-like retrieval."""

    def __init__(self, storage_path: Optional[str] = None):
        self._facts: list[Fact] = []
        self.storage_path = Path(storage_path) if storage_path else None
        if self.storage_path and self.storage_path.exists():
            self._load()

    def add_fact(self, entity: str, relation: str, value: str,
                 confidence: float = 1.0, metadata: Optional[dict] = None) -> Fact:
        """Add or update a fact. Deduplicates by (entity, relation, value)."""
        # Check for duplicates
        for f in self._facts:
            if f.entity == entity and f.relation == relation and f.value == value:
                f.confidence = max(f.confidence, confidence)
                return f
        fact = Fact(
            content=f"{entity} {relation} {value}",
            entity=entity,
            relation=relation,
            value=value,
            confidence=confidence,
            metadata=metadata or {},
        )
        self._facts.append(fact)
        self._save_if_needed()
        return fact

    def recall(self, query: str, k: int = 5, entity_filter: Optional[str] = None) -> list[Fact]:
        """Recall facts relevant to a query."""
        facts = self._facts
        if entity_filter:
            facts = [f for f in facts if f.entity == entity_filter]
        query_words = set(query.lower().split())
        scored = []
        for f in facts:
            text = f.content.lower()
            score = sum(1 for w in query_words if w in text) * f.confidence
            if score > 0:
                scored.append((score, f))
        scored.sort(key=lambda x: -x[0])
        return [f for _, f in scored[:k]]

    def get_all(self) -> list[Fact]:
        return list(self._facts)

    def _save_if_needed(self):
        if self.storage_path:
            self._save()

    def _save(self):
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = []
        for f in self._facts:
            data.append({
                "content": f.content,
                "timestamp": f.timestamp,
                "entity": f.entity,
                "relation": f.relation,
                "value": f.value,
                "confidence": f.confidence,
                "metadata": f.metadata,
            })
        self.storage_path.write_text(json.dumps(data, ensure_ascii=False))

    def _load(self):
        try:
            data = json.loads(self.storage_path.read_text())
            for item in data:
                self._facts.append(Fact(**item))
        except (json.JSONDecodeError, KeyError):
            pass

    def count(self) -> int:
        return len(self._facts)


class ProceduralMemory:
    """Learned skills / SOPs from successful trajectories."""

    def __init__(self, storage_path: Optional[str] = None):
        self._skills: list[Skill] = []
        self.storage_path = Path(storage_path) if storage_path else None
        if self.storage_path and self.storage_path.exists():
            self._load()

    def add_skill(self, trigger: str, steps: list[str],
                  tools_used: Optional[list[str]] = None, metadata: Optional[dict] = None) -> Skill:
        """Register a new skill."""
        skill = Skill(
            content=f"Trigger: {trigger}\nSteps: {'; '.join(steps)}",
            trigger=trigger,
            steps=steps,
            tools_used=tools_used or [],
            metadata=metadata or {},
        )
        self._skills.append(skill)
        self._save_if_needed()
        return skill

    def find_skill(self, query: str) -> Optional[Skill]:
        """Find the best matching skill for a query."""
        query_lower = query.lower()
        best = None
        best_score = 0
        for s in self._skills:
            score = sum(1 for w in query_lower.split() if w in s.trigger.lower() or w in s.content.lower())
            if score > best_score:
                best_score = score
                best = s
        return best if best_score > 0 else None

    def list_skills(self) -> list[Skill]:
        return list(self._skills)

    def record_success(self, trigger: str, steps: list[str], tools_used: list[str]):
        """Record a successful execution, either updating existing or adding new skill."""
        existing = self.find_skill(trigger)
        if existing:
            existing.success_count += 1
            existing.tools_used = list(set(existing.tools_used + tools_used))
        else:
            self.add_skill(trigger, steps, tools_used)

    def _save_if_needed(self):
        if self.storage_path:
            self._save()

    def _save(self):
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = []
        for s in self._skills:
            data.append({
                "content": s.content,
                "timestamp": s.timestamp,
                "trigger": s.trigger,
                "steps": s.steps,
                "success_count": s.success_count,
                "tools_used": s.tools_used,
                "metadata": s.metadata,
            })
        self.storage_path.write_text(json.dumps(data, ensure_ascii=False))

    def _load(self):
        try:
            data = json.loads(self.storage_path.read_text())
            for item in data:
                self._skills.append(Skill(**item))
        except (json.JSONDecodeError, KeyError):
            pass


class ReflectiveMemory:
    """Periodic self-summarization / insight generation."""

    def __init__(self, storage_path: Optional[str] = None):
        self._reflections: list[Reflection] = []
        self.storage_path = Path(storage_path) if storage_path else None
        if self.storage_path and self.storage_path.exists():
            self._load()

    def add_reflection(self, insights: list[str],
                       source_layers: Optional[list[str]] = None,
                       metadata: Optional[dict] = None):
        """Store a reflection / insight."""
        reflection = Reflection(
            content="\n".join(insights),
            insights=insights,
            source_layers=source_layers or [],
            metadata=metadata or {},
        )
        self._reflections.append(reflection)
        self._save_if_needed()

    def get_insights(self, k: int = 5) -> list[Reflection]:
        return self._reflections[-k:]

    def _save_if_needed(self):
        if self.storage_path:
            self._save()

    def _save(self):
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = []
        for r in self._reflections:
            data.append({
                "content": r.content,
                "timestamp": r.timestamp,
                "insights": r.insights,
                "source_layers": r.source_layers,
                "metadata": r.metadata,
            })
        self.storage_path.write_text(json.dumps(data, ensure_ascii=False))

    def _load(self):
        try:
            data = json.loads(self.storage_path.read_text())
            for item in data:
                self._reflections.append(Reflection(**item))
        except (json.JSONDecodeError, KeyError):
            pass


# ---------------------------------------------------------------------------
# Unified Layered Memory
# ---------------------------------------------------------------------------

class LayeredMemory:
    """Unified interface to the five-layer memory system.

    Usage:
        mem = LayeredMemory(user_id="u-1024", base_dir="./work_space/memory")
        mem.working.add("user", "What's my coffee preference?")
        mem.episodic.add_episode("sess-1", "I like lattes", "Noted!")
        mem.semantic.add_fact("user", "prefers", "latte without sugar")
        ctx = mem.recall("coffee recommendation")
    """

    def __init__(self, user_id: str = "default", base_dir: Optional[str] = None):
        self.user_id = user_id
        base = Path(base_dir or f"./work_space/memory/{user_id}")

        self.working = WorkingMemory()
        self.episodic = EpisodicMemory(storage_path=str(base / "episodic.json"))
        self.semantic = SemanticMemory(storage_path=str(base / "semantic.json"))
        self.procedural = ProceduralMemory(storage_path=str(base / "procedural.json"))
        self.reflective = ReflectiveMemory(storage_path=str(base / "reflective.json"))

    def recall(self, query: str, k_per_layer: Optional[dict[str, int]] = None) -> dict[str, Any]:
        """Recall from all layers for a given query."""
        k = k_per_layer or {"episodic": 3, "semantic": 5, "procedural": 2, "reflective": 2}
        return {
            "working": self.working.get_context(),
            "episodic": self.episodic.search(query, k=k.get("episodic", 3)),
            "semantic": self.semantic.recall(query, k=k.get("semantic", 5)),
            "procedural": [self.procedural.find_skill(query)],
            "reflective": self.reflective.get_insights(k.get("reflective", 2)),
        }

    def format_context(self, query: str) -> str:
        """Format all recalled context into a single prompt-ready string."""
        ctx = self.recall(query)
        parts = []

        working = ctx["working"]
        if working:
            parts.append(f"## Recent Conversation\n{working}")

        semantic = ctx["semantic"]
        if semantic:
            facts = "\n".join(f"- {f.content}" for f in semantic)
            parts.append(f"## Known Facts\n{facts}")

        episodic = ctx["episodic"]
        if episodic:
            episodes = "\n".join(f"- {e.query} -> {e.response}" for e in episodic)
            parts.append(f"## Past Episodes\n{episodes}")

        procedural = ctx["procedural"]
        skills = [s for s in procedural if s is not None]
        if skills:
            skill_text = "\n".join(f"- {s.trigger}: {'; '.join(s.steps)}" for s in skills)
            parts.append(f"## Relevant Skills\n{skill_text}")

        return "\n\n".join(parts) if parts else ""

    def write_episode(self, content: str, session_id: str = ""):
        """Convenience: write a semantic fact from free-form text."""
        self.episodic.add_episode(session_id, content, "", tags=["auto"])

    def stats(self) -> dict:
        return {
            "user_id": self.user_id,
            "working_turns": len(self.working._buffer),
            "episodic_count": self.episodic.count(),
            "semantic_count": self.semantic.count(),
            "procedural_count": len(self.procedural._skills),
            "reflective_count": len(self.reflective._reflections),
        }
