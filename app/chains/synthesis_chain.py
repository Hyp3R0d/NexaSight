"""
app/chains/synthesis_chain.py
=============================
Synthesis / Report Chain: aggregates multi-agent outputs into a structured report.

Output schema: SynthesisReport (strict Pydantic model, never free text)

Design:
- Takes agent_outputs dict from GraphState and produces a structured synthesis
- Uses LCEL composition pattern (prompt | model | parser)
- Mock-friendly: can produce a deterministic aggregation when LLM unavailable
- Always returns ChainResult with SynthesisReport as output
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.chains.base import BaseChain, ChainContext, ChainResult, ChainRunnable
from app.chains.parser import StructuredOutputParser, ParserResult, ParserRepairConfig

logger = logging.getLogger(__name__)


class SynthesisReport(BaseModel):
    """Structured output of the synthesis chain."""
    summary: str = Field(default="", description="High-level summary of all agent outputs")
    key_findings: List[str] = Field(default_factory=list, description="Key findings extracted from agent outputs")
    agent_contributions: Dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of agent_id -> contribution summary",
    )
    conflicts_or_gaps: List[str] = Field(
        default_factory=list,
        description="Conflicting results or gaps identified during synthesis",
    )
    recommendations: List[str] = Field(default_factory=list, description="Recommendations based on synthesis")
    confidence_score: float = Field(default=0.8, ge=0.0, le=1.0)
    metadata: Dict[str, Any] = Field(default_factory=dict)


SYNTHESIS_PROMPT = """You are a synthesis agent in a multi-agent system.
Given the following outputs from multiple agents, produce a comprehensive synthesis report.

Agent outputs:
{agent_outputs}

Original request: {query}

Produce a structured report with:
1. summary: overall summary
2. key_findings: list of key findings
3. agent_contributions: what each agent contributed (agent_id -> summary)
4. conflicts_or_gaps: any conflicting results or information gaps
5. recommendations: actionable recommendations
6. confidence_score: your confidence in the synthesis (0.0-1.0)

Respond ONLY with a valid JSON object. No extra text."""


class SynthesisChain(BaseChain):
    """
    Synthesis chain: aggregates multi-agent outputs into a structured report.

    Two modes:
    1. LCEL mode: uses prompt | model | parser composition
    2. Deterministic aggregation: combines outputs when LLM unavailable

    Always returns ChainResult with SynthesisReport as output.
    """

    def __init__(
        self,
        runnable: Optional[ChainRunnable] = None,
        parser: Optional[StructuredOutputParser] = None,
    ):
        self._runnable = runnable
        self._parser = parser or create_synthesis_parser()

    def invoke(self, context: ChainContext) -> ChainResult:
        """Synthesize agent outputs using LCEL chain or deterministic aggregation."""
        if self._runnable is not None:
            return self._invoke_via_lcel(context)
        return self._invoke_via_deterministic(context)

    async def ainvoke(self, context: ChainContext) -> ChainResult:
        """Async version."""
        if self._runnable is not None:
            raw = await self._runnable.ainvoke({
                "query": context.query,
                "agent_outputs": context.shared_context.get("agent_outputs", {}),
            })
            raw_str = raw if isinstance(raw, str) else str(raw)
            parse_result = self._parser.parse(raw_str)
            return self._build_chain_result(context, parse_result)
        return self._invoke_via_deterministic(context)

    def _invoke_via_lcel(self, context: ChainContext) -> ChainResult:
        """LCEL-based synthesis: prompt | model | parser."""
        try:
            agent_outputs = context.shared_context.get("agent_outputs", {})
            raw = self._runnable.invoke({
                "query": context.query,
                "agent_outputs": json_safe_dumps(agent_outputs),
            })
            raw_str = raw if isinstance(raw, str) else str(raw)
            parse_result = self._parser.parse(raw_str)
            return self._build_chain_result(context, parse_result)
        except Exception as e:
            logger.warning(f"LCEL synthesis failed: {e}, falling back to deterministic")
            return self._invoke_via_deterministic(context)

    def _invoke_via_deterministic(self, context: ChainContext) -> ChainResult:
        """Deterministic aggregation: combines outputs without LLM."""
        agent_outputs = context.shared_context.get("agent_outputs", {})

        if not agent_outputs:
            report = SynthesisReport(
                summary="No agent outputs available for synthesis",
                confidence_score=0.0,
            )
        elif len(agent_outputs) == 1:
            agent_id, output = next(iter(agent_outputs.items()))
            output_str = str(output) if not isinstance(output, str) else output
            report = SynthesisReport(
                summary=output_str[:200] if len(output_str) > 200 else output_str,
                key_findings=[output_str],
                agent_contributions={agent_id: output_str},
                confidence_score=0.7,
            )
        else:
            contributions = {}
            findings = []
            for agent_id, output in agent_outputs.items():
                output_str = str(output) if not isinstance(output, str) else output
                contributions[agent_id] = output_str[:100] if len(output_str) > 100 else output_str
                findings.append(f"[{agent_id}]: {output_str[:80]}")

            combined = " | ".join(contributions.values())
            report = SynthesisReport(
                summary=f"Aggregated synthesis from {len(agent_outputs)} agents",
                key_findings=findings,
                agent_contributions=contributions,
                confidence_score=0.6,
            )

        return ChainResult(
            success=True,
            output=report,
            output_schema_name="SynthesisReport",
            parse_attempts=0,
            was_repaired=False,
        )

    def _build_chain_result(
        self,
        context: ChainContext,
        parse_result: ParserResult,
    ) -> ChainResult:
        """Convert ParserResult into ChainResult."""
        if parse_result.success and parse_result.parsed_output is not None:
            return ChainResult(
                success=True,
                output=parse_result.parsed_output,
                output_schema_name="SynthesisReport",
                parse_attempts=parse_result.repair_attempts,
                was_repaired=parse_result.was_repaired,
                repair_log=parse_result.repair_log,
                metadata={"original_raw": parse_result.original_raw},
            )
        else:
            logger.warning("Synthesis parse failed, falling back to deterministic aggregation")
            return self._invoke_via_deterministic(context)


def create_synthesis_parser(
    repair_config: Optional[ParserRepairConfig] = None,
) -> StructuredOutputParser:
    """Create a StructuredOutputParser for SynthesisReport."""
    return StructuredOutputParser(
        target_schema=SynthesisReport,
        repair_config=repair_config or ParserRepairConfig(),
    )


def json_safe_dumps(obj: Any) -> str:
    """Safe JSON dump that handles non-serializable types."""
    import json
    try:
        return json.dumps(obj, default=str, ensure_ascii=False)
    except Exception:
        return str(obj)