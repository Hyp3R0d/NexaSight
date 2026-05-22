"""
app/core/observability/replay.py
================================
Graph Replay & State Navigation.

Leverages LangGraph's checkpointer to view past states and replay or fork 
execution from a specific state point.
"""
import logging
from typing import Any, Dict, List, Optional

from langgraph.graph.state import CompiledStateGraph

logger = logging.getLogger(__name__)

class GraphReplayManager:
    """
    Manager for tracing and replaying graph execution via checkpointer.
    Requires a CompiledStateGraph that has a checkpointer attached.
    """
    def __init__(self, compiled_graph: CompiledStateGraph):
        self.graph = compiled_graph
        if not self.graph.checkpointer:
            logger.warning("GraphReplayManager initialized without a checkpointer. Replay features disabled.")

    def get_state_history(self, thread_id: str) -> List[Dict[str, Any]]:
        """Retrieve the ordered history of states for a given thread."""
        if not self.graph.checkpointer:
            return []
            
        config = {"configurable": {"thread_id": thread_id}}
        
        # In LangGraph, checkpointer returns state history
        # We simulate the interface wrapper here.
        history = []
        try:
            for state_snapshot in self.graph.get_state_history(config):
                history.append({
                    "state_id": state_snapshot.config["configurable"].get("checkpoint_id"),
                    "next": state_snapshot.next,
                    "values": state_snapshot.values
                })
        except Exception as e:
            logger.error(f"Failed to fetch state history: {e}")
            
        return history

    def fork_and_replay(self, thread_id: str, checkpoint_id: str, state_updates: Optional[Dict[str, Any]] = None) -> Any:
        """
        Replay execution from a specific checkpoint, optionally applying updates.
        Useful for fixing a bad schema and re-running the node.
        """
        if not self.graph.checkpointer:
            raise ValueError("Checkpointer required for replay.")
            
        config = {"configurable": {"thread_id": thread_id, "checkpoint_id": checkpoint_id, "checkpoint_ns": ""}}
        
        logger.info(f"[Replay] Forking from thread {thread_id} at checkpoint {checkpoint_id}")
        
        if state_updates:
            logger.info(f"[Replay] Applying manual state updates: {list(state_updates.keys())}")
            self.graph.update_state(config, state_updates)
            
        # Resume execution (None invokes stream/run using the current checkpoint context)
        return self.graph.invoke(None, config)
