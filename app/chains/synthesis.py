"""
app/chains/synthesis.py
=======================
Synthesis / Report Chain.

Uses LCEL to combine multiple subagent outputs into a coherent final response.
Deterministic schema validation ensures the final result contains proper structure.
"""
from typing import Any, Dict, List
from pydantic import BaseModel, Field

from langchain_core.language_models import BaseLanguageModel
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnableSerializable

from app.chains.base import create_structured_chain

class FinalSynthesis(BaseModel):
    """Schema for final synthesized output."""
    executive_summary: str = Field(..., description="High level summary of the findings")
    detailed_report: str = Field(..., description="In-depth explanation and combination of all sub-tasks")
    confidence: float = Field(default=1.0)
    unresolved_issues: List[str] = Field(default_factory=list, description="List of tasks or issues that could not be completed")

_SYNTHESIS_PROMPT = """You are the final synthesizer agent.
Your job is to read the original user request and the collected outputs from various agents, 
and formulate a final, coherent response.

Original Request: {request}

Collected Outputs:
{task_results}

Provide your decision strictly in JSON matching the requested schema.
"""

def create_synthesis_chain(llm: BaseLanguageModel) -> RunnableSerializable[Dict[str, Any], Any]:
    """Factory to create the synthesis LCEL chain."""
    prompt = PromptTemplate.from_template(_SYNTHESIS_PROMPT)
    
    return create_structured_chain(
        prompt=prompt,
        llm=llm,
        output_schema=FinalSynthesis
    )
