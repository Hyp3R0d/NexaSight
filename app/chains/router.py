"""
app/chains/router.py
====================
Deterministic Router Classification Chain.

Uses LCEL to classify an incoming request into a specific graph route
(e.g., TEAM, SUBAGENT, HUMAN). This is used by the router_node in the graph.
"""
from typing import Any, Dict
from pydantic import BaseModel, Field

from langchain_core.language_models import BaseLanguageModel
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnableSerializable

from app.chains.base import create_structured_chain
from app.chains.parser import ParserRepairConfig


class RouteDecision(BaseModel):
    """Schema for routing decisions."""
    next_route: str = Field(
        ..., 
        description="Must be one of: 'team_dispatcher', 'subagent_executor', 'human_check'"
    )
    reasoning: str = Field(..., description="Brief reason for this routing decision")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


_ROUTER_PROMPT_TEMPLATE = """You are the master router for a multi-agent system.
Analyze the user request and determine the most appropriate execution path.

Paths available:
1. "team_dispatcher": The request requires collaboration among multiple specialized agents.
2. "subagent_executor": The request is simple and can be handled by a single specialized agent.
3. "human_check": The request involves high risk, extreme ambiguity, or explicit human approval.

User Request: {task_description}

Provide your decision strictly in JSON matching the requested schema.
"""

def create_router_chain(llm: BaseLanguageModel) -> RunnableSerializable[Dict[str, Any], Any]:
    """Factory to create the router LCEL chain."""
    prompt = PromptTemplate.from_template(_ROUTER_PROMPT_TEMPLATE)
    
    # Enable aggressive repair for routing to ensure system stability
    repair_config = ParserRepairConfig(
        max_repair_attempts=3,
        extract_json_from_text=True,
        fix_single_quotes=True
    )
    
    return create_structured_chain(
        prompt=prompt,
        llm=llm,
        output_schema=RouteDecision,
        repair_config=repair_config
    )
