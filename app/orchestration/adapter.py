"""
app/orchestration/adapter.py
=============================
LangGraph Adapter / Façade.
Wraps LangGraph's StateGraph + MemorySaver checkpoint,
providing durable execution, checkpoint, resume, and interrupt.

This adapter isolates LangGraph API from Co-Sight's internal logic,
so LangGraph version changes only affect this single file.

Constraints:
- LangGraph is ONLY a runtime/orchestration layer here
- Business logic stays in node functions (nodes.py)
- Node functions are pure, side-effects isolated
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional, Sequence, Type, Union

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from app.orchestration.state import AgentGraphState as GraphState
from app.orchestration.nodes import (
    router_node,
    planner_node,
    team_dispatcher_node,
    subagent_executor_node,
    synthesis_node,
    human_check_node,
)

logger = logging.getLogger(__name__)


def _should_continue_after_router(state: GraphState) -> str:
    """Conditional edge: after router, which node to go to next."""
    phase = state.phase
    if phase == GraphPhase.PLANNING:
        return "planner"
    elif phase == GraphPhase.DISPATCHING:
        return "team_dispatcher"
    elif phase == GraphPhase.EXECUTING:
        return "subagent_executor"
    elif phase == GraphPhase.HANDOFF:
        return "subagent_executor"
    elif phase == GraphPhase.HUMAN_CHECK:
        return "human_check"
    elif phase == GraphPhase.SYNTHESIZING:
        return "synthesis"
    elif phase == GraphPhase.COMPLETED:
        return END
    elif phase == GraphPhase.FAILED:
        return END
    else:
        return "router"


def _should_continue_after_executor(state: GraphState) -> str:
    """After execution, either loop back to router or go to synthesis."""
    if state.phase == GraphPhase.SYNTHESIZING:
        return "synthesis"
    elif state.is_complete():
        return END
    else:
        return "router"


def _should_continue_after_human_check(state: GraphState) -> str:
    """After human check, resume based on approval result."""
    if state.human_approved is None:
        return END
    elif state.human_approved:
        return "router"
    else:
        return END


class LangGraphAdapter:
    """
    Façade that creates, compiles, and runs the LangGraph StateGraph.
    Provides:
    - build_graph(): construct the graph
    - run(): invoke graph with initial state
    - resume(): resume from checkpoint after interrupt
    - get_checkpoint(): retrieve saved checkpoint
    """

    def __init__(self, checkpointer: Optional[MemorySaver] = None):
        self.checkpointer = checkpointer or MemorySaver()
        self.graph = self._build_and_compile()

    def _build_and_compile(self) -> Any:
        """Build the StateGraph and compile with checkpointer."""
        graph = StateGraph(GraphState)

        graph.add_node("router", router_node)
        graph.add_node("planner", planner_node)
        graph.add_node("team_dispatcher", team_dispatcher_node)
        graph.add_node("subagent_executor", subagent_executor_node)
        graph.add_node("synthesis", synthesis_node)
        graph.add_node("human_check", human_check_node)

        graph.set_entry_point("router")

        graph.add_conditional_edges(
            "router",
            _should_continue_after_router,
            {
                "planner": "planner",
                "team_dispatcher": "team_dispatcher",
                "subagent_executor": "subagent_executor",
                "synthesis": "synthesis",
                "human_check": "human_check",
                END: END,
            },
        )

        graph.add_edge("planner", "router")
        graph.add_edge("team_dispatcher", "router")

        graph.add_conditional_edges(
            "subagent_executor",
            _should_continue_after_executor,
            {
                "synthesis": "synthesis",
                "router": "router",
                END: END,
            },
        )

        graph.add_edge("synthesis", END)

        graph.add_conditional_edges(
            "human_check",
            _should_continue_after_human_check,
            {
                "router": "router",
                END: END,
            },
        )

        compiled = graph.compile(
            checkpointer=self.checkpointer,
            interrupt_before=["human_check"],
        )
        logger.info("LangGraph adapter: graph compiled successfully")
        return compiled

    def run(
        self,
        initial_state: Union[GraphState, Dict[str, Any]],
        config: Optional[Dict[str, Any]] = None,
    ) -> GraphState:
        """
        Invoke graph with initial state.
        Returns the final GraphState (or state at interrupt point).
        """
        if isinstance(initial_state, dict):
            initial_state = GraphState(**initial_state)

        config = config or {"configurable": {"thread_id": initial_state.run_id}}

        logger.info(
            f"LangGraph adapter: running graph for run_id={initial_state.run_id}"
        )

        result = self.graph.invoke(
            initial_state.model_dump(),
            config=config,
        )

        return GraphState(**result)

    def resume(
        self,
        thread_id: str,
        human_approved: bool = True,
        config: Optional[Dict[str, Any]] = None,
    ) -> GraphState:
        """
        Resume from checkpoint (typically after human-in-the-loop interrupt).
        Updates human_approved and continues execution.
        """
        config = config or {"configurable": {"thread_id": thread_id}}

        logger.info(f"LangGraph adapter: resuming graph for thread_id={thread_id}")

        resume_input = {"human_approved": human_approved}

        result = self.graph.invoke(
            resume_input,
            config=config,
        )

        return GraphState(**result)

    def get_state(self, thread_id: str) -> Optional[GraphState]:
        """Get current state snapshot from checkpoint."""
        config = {"configurable": {"thread_id": thread_id}}
        try:
            state_snapshot = self.graph.get_state(config)
            if state_snapshot and state_snapshot.values:
                return GraphState(**state_snapshot.values)
            return None
        except Exception as e:
            logger.warning(f"Failed to get state for thread {thread_id}: {e}")
            return None

    def get_checkpoint_history(self, thread_id: str) -> Sequence:
        """Get checkpoint history for a thread."""
        config = {"configurable": {"thread_id": thread_id}}
        try:
            return list(self.graph.get_state_history(config))
        except Exception as e:
            logger.warning(f"Failed to get checkpoint history for thread {thread_id}: {e}")
            return []