"""
app/knowledge/memory.py
=======================
Session Memory & Long-term Memory abstractions.

Separates ephemeral state (session) from durable state (long-term).
"""
import logging
from typing import Any, Dict, List, Optional

from langchain_core.messages import BaseMessage

logger = logging.getLogger(__name__)

class SessionMemory:
    """
    In-memory storage for the current graph session.
    Automatically cleared or lost when the session ends if not persisted.
    """
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.messages: List[BaseMessage] = []
        self.state_vars: Dict[str, Any] = {}

    def append_message(self, message: BaseMessage) -> None:
        self.messages.append(message)

    def set_var(self, key: str, value: Any) -> None:
        self.state_vars[key] = value

    def get_var(self, key: str) -> Any:
        return self.state_vars.get(key)


class LongTermMemory:
    """
    Interface for persistent storage (e.g., SQLite, Redis).
    Used to recall user preferences or past entity observations across sessions.
    """
    def __init__(self):
        # Mock storage for tests
        self._store: Dict[str, Dict[str, Any]] = {}

    def save_entity(self, user_id: str, key: str, value: Any) -> None:
        if user_id not in self._store:
            self._store[user_id] = {}
        self._store[user_id][key] = value
        logger.info(f"Saved long-term memory for user '{user_id}': {key}")

    def get_entity(self, user_id: str, key: str) -> Optional[Any]:
        return self._store.get(user_id, {}).get(key)
