"""
app/orchestration — LangGraph Runtime & Orchestration Layer
=============================================================
Provides graph-based durable execution for Co-Sight's multi-agent system.

Architecture:
- GraphState: unified state schema compatible with LangGraph StateGraph
- Graph nodes: router / planner / team_dispatcher / subagent_executor / synthesis / human_check
- LangGraphAdapter: façade that wraps LangGraph StateGraph + checkpoint/resume
- Two collaboration modes: subagent-as-tool and state-driven handoff
"""
from app.orchestration.state import AgentGraphState
from app.orchestration.nodes import (
    router_node,
    planner_node,
    team_dispatcher_node,
    subagent_executor_node,
    synthesis_node,
    human_check_node,
)

__all__ = [
    "AgentGraphState",
    "router_node",
    "planner_node",
    "team_dispatcher_node",
    "subagent_executor_node",
    "synthesis_node",
    "human_check_node",
]