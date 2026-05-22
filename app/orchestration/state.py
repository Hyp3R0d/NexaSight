"""
app/orchestration/state.py
==========================
LangGraph 的统一状态模式 (State Schema)。
采用 TypedDict 结合 operator 聚合，满足 LangGraph 状态传递要求。

预留了：
- team_state：集成 Step 2 的 Multi-Agent 状态
- multimodal_context：为后续多模态感知预留
- rag_context：为后续知识检索预留
"""
from typing import Annotated, Any, Dict, List, Optional, TypedDict
import operator

from langchain_core.messages import BaseMessage
from app.core.schemas import AgentRequest, ErrorInfo
from app.multiagent.schemas import HandoffRequest, TeamState

def merge_messages(left: List[BaseMessage], right: List[BaseMessage]) -> List[BaseMessage]:
    """LangGraph message reducer: append new messages."""
    if not left:
        return right
    if not right:
        return left
    return left + right

def merge_dicts(left: Dict[str, Any], right: Dict[str, Any]) -> Dict[str, Any]:
    """LangGraph dict reducer: update dictionary."""
    if not left:
        return right
    if not right:
        return left
    merged = left.copy()
    merged.update(right)
    return merged

class AgentGraphState(TypedDict):
    """
    LangGraph State Schema for the enterprise agent platform.
    """
    # 核心 IO 与通信
    request: AgentRequest
    messages: Annotated[List[BaseMessage], merge_messages]
    
    # 路由与控制流
    next_node: str
    error: Optional[ErrorInfo]
    interrupt_flag: bool
    
    # Multi-Agent 与任务上下文
    team_state: Optional[TeamState]
    current_agent_id: Optional[str]
    handoff_request: Optional[HandoffRequest]
    
    # 预留扩展槽 (Step 5+)
    multimodal_context: Annotated[Dict[str, Any], merge_dicts]
    rag_context: Annotated[Dict[str, Any], merge_dicts]
    final_output: Optional[str]