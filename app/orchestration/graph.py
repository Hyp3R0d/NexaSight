"""
app/orchestration/graph.py
==========================
组装并编译 LangGraph 状态机。
定义节点和边，配置 checkpointing（持久化内存），提供统一运行时。
"""
import logging
from typing import Literal

from langgraph.graph import StateGraph, END, START
from langgraph.checkpoint.memory import MemorySaver

from app.orchestration.state import AgentGraphState
from app.orchestration.nodes import (
    planner_node,
    router_node,
    team_dispatcher_node,
    subagent_executor_node,
    human_check_node,
    synthesis_node,
)

logger = logging.getLogger(__name__)

def route_next(state: AgentGraphState) -> Literal["planner", "team_dispatcher", "subagent_executor", "human_check", "synthesis", "END"]:
    """条件路由函数：根据 state['next_node'] 决定下一跳。"""
    next_node = state.get("next_node")
    
    if next_node == "END" or state.get("error"):
        return END
        
    # Map raw strings to valid literal graph node names
    valid_nodes = {"planner", "team_dispatcher", "subagent_executor", "human_check", "synthesis"}
    if next_node in valid_nodes:
        return next_node
        
    logger.warning(f"Unknown next_node routing '{next_node}', defaulting to END.")
    return END


def create_agent_graph() -> StateGraph:
    """构建多智能体编排图。"""
    builder = StateGraph(AgentGraphState)

    # 1. 注册 Nodes
    builder.add_node("planner", planner_node)
    builder.add_node("router", router_node)
    builder.add_node("team_dispatcher", team_dispatcher_node)
    builder.add_node("subagent_executor", subagent_executor_node)
    builder.add_node("human_check", human_check_node)
    builder.add_node("synthesis", synthesis_node)

    # 2. 定义 Edges
    # 入口直接到 planner
    builder.add_edge(START, "planner")
    
    # 各种执行节点处理完后，都回拨给 router 决策下一步
    builder.add_edge("planner", "router")
    builder.add_edge("team_dispatcher", "router")
    builder.add_edge("subagent_executor", "router")
    builder.add_edge("human_check", "router")
    
    # Synthesis 完成后结束
    builder.add_edge("synthesis", END)

    # 3. 动态条件边 (Conditional Edges from Router)
    builder.add_conditional_edges(
        "router", 
        route_next,
        {
            "planner": "planner",
            "team_dispatcher": "team_dispatcher",
            "subagent_executor": "subagent_executor",
            "human_check": "human_check",
            "synthesis": "synthesis",
            END: END
        }
    )

    return builder

def compile_agent_graph(checkpointer=None):
    """编译图结构为可运行实体，默认注入 MemorySaver 作为持久化底座。"""
    builder = create_agent_graph()
    
    if checkpointer is None:
        # Default durable memory for state checkpoints and interrupts
        checkpointer = MemorySaver()
        
    logger.info("Compiling NexaSight AgentGraph with checkpointer.")
    return builder.compile(
        checkpointer=checkpointer,
        interrupt_before=["human_check"] # 声明在进入 human_check 节点前自动中断 (LangGraph feature)
    )
