from typing import Dict, List, Any
from app.core.base import BaseMemory
from app.core.schemas import MemoryRecord, UnifiedContext

class LocalMemory(BaseMemory):
    """
    Volatile dictionary-backed short term session tracking mapping session_ids to contexts.
    """
    
    def __init__(self, window_size: int = 20):
        self._sessions: Dict[str, List[MemoryRecord]] = {}
        self.window_size = window_size
        
        # Placeholder for vector database long term hook
        self._long_term_placeholder: List[Any] = []

    def add_record(self, session_id: str, record: MemoryRecord) -> None:
        if session_id not in self._sessions:
            self._sessions[session_id] = []
            
        self._sessions[session_id].append(record)
        
        # Truncate to sliding window limits
        if len(self._sessions[session_id]) > self.window_size:
            self._sessions[session_id].pop(0)

    def search(self, session_id: str, query: Any, top_k: int = 5) -> List[MemoryRecord]:
        if session_id not in self._sessions:
            return []
            
        # Simplistic short-term fetch bypassing expensive semantic queries
        records = self._sessions[session_id]
        return records[-top_k:] if len(records) > top_k else records
        
    def clear(self, session_id: str):
        if session_id in self._sessions:
            del self._sessions[session_id]
