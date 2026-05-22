"""
app/chains/router_chain.py
==========================
Router Classification Chain: classifies request modality and routing intent.

This chain determines:
- Which agent role should handle the request (planner, researcher, executor, etc.)
- What modality the request involves (text, image, audio, video, multimodal)
- Whether the request needs ReAct reasoning or deterministic processing

Output schema: RouterClassificationResult (strict Pydantic model, never free text)

Design:
- Uses LCEL composition pattern (prompt | model | parser)
- Mock-friendly: can be instantiated without a real LLM
- Falls back to heuristic classification when LLM is unavailable
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.chains.base import BaseChain, ChainContext, ChainResult, ChainRunnable
from app.chains.parser import StructuredOutputParser, ParserResult, ParserRepairConfig
from app.multiagent.schemas import AgentRole, ModalityType
from app.orchestration.state import GraphPhase

logger = logging.getLogger(__name__)


class RouterClassificationResult(BaseModel):
    """Structured output of the router classification chain."""
    primary_role: AgentRole = Field(
        default=AgentRole.COORDINATOR,
        description="Which agent role should primarily handle this request",
    )
    modality: ModalityType = Field(
        default=ModalityType.TEXT,
        description="Primary modality of the request",
    )
    needs_react: bool = Field(
        default=False,
        description="Whether this request needs ReAct reasoning (vs deterministic chain)",
    )
    confidence: float = Field(
        default=0.8,
        ge=0.0,
        le=1.0,
        description="Confidence score of the classification",
    )
    secondary_roles: List[AgentRole] = Field(
        default_factory=list,
        description="Additional agent roles that may be needed",
    )
    routing_reason: str = Field(
        default="",
        description="Explanation of why this routing was chosen",
    )


ROUTER_CLASSIFICATION_PROMPT = """You are a request classifier for a multi-agent system.
Given the following request, classify it into:
1. primary_role: which agent role should handle it (planner, researcher, executor, critic, coordinator, writer, analyst)
2. modality: what type of content is involved (text, image, audio, video, multimodal)
3. needs_react: whether the request requires iterative reasoning with tool usage (true/false)
4. confidence: your confidence in this classification (0.0-1.0)
5. secondary_roles: any additional agent roles needed
6. routing_reason: why this routing was chosen

Request: {query}

Respond ONLY with a valid JSON object matching this schema. No extra text."""


MODALITY_KEYWORDS: Dict[str, List[str]] = {
    "image": ["image", "picture", "photo", "visual", "screenshot", "图", "图片", "照片", "视觉"],
    "audio": ["audio", "voice", "sound", "speech", "music", "音频", "语音", "声音"],
    "video": ["video", "movie", "clip", "animation", "视频", "影片"],
    "multimodal": ["multimodal", "mixed", "multi-modal", "多模态"],
}

ROLE_KEYWORDS: Dict[str, List[str]] = {
    "planner": ["plan", "strategy", "roadmap", "organize", "规划", "策略", "路线"],
    "researcher": ["search", "find", "lookup", "investigate", "检索", "搜索", "调研"],
    "executor": ["execute", "run", "perform", "implement", "执行", "运行", "实现"],
    "writer": ["write", "compose", "draft", "document", "写作", "撰写", "起草"],
    "analyst": ["analyze", "evaluate", "assess", "metric", "分析", "评估", "指标"],
    "critic": ["review", "critique", "feedback", "improve", "评审", "反馈", "改进"],
}

REACT_KEYWORDS: List[str] = [
    "step by step", "reasoning", "figure out", "solve", "calculate",
    "推理", "分步", "解决", "计算", "逐步",
    "what if", "hypothesis", "experiment", "假设", "实验",
]


class RouterClassificationChain(BaseChain):
    """
    Router classification chain.
    Classifies request -> (role, modality, needs_react, confidence).

    Two modes:
    1. LCEL mode: uses prompt | model | parser composition
    2. Heuristic fallback: regex-based classification when LLM unavailable

    Always returns ChainResult with RouterClassificationResult as output.
    """

    def __init__(
        self,
        runnable: Optional[ChainRunnable] = None,
        parser: Optional[StructuredOutputParser] = None,
    ):
        self._runnable = runnable
        self._parser = parser or create_router_parser()

    def invoke(self, context: ChainContext) -> ChainResult:
        """Classify the request using LCEL chain or heuristic fallback."""
        if self._runnable is not None:
            return self._invoke_via_lcel(context)
        return self._invoke_via_heuristic(context)

    async def ainvoke(self, context: ChainContext) -> ChainResult:
        """Async version — delegates to heuristic for now (LCEL async requires real LLM)."""
        if self._runnable is not None:
            raw = await self._runnable.ainvoke({"query": context.query})
            raw_str = raw if isinstance(raw, str) else str(raw)
            parse_result = self._parser.parse(raw_str)
            return self._build_chain_result(context, parse_result)
        return self._invoke_via_heuristic(context)

    def _invoke_via_lcel(self, context: ChainContext) -> ChainResult:
        """LCEL-based classification: prompt | model | parser."""
        try:
            raw = self._runnable.invoke({"query": context.query})
            raw_str = raw if isinstance(raw, str) else str(raw)
            parse_result = self._parser.parse(raw_str)
            return self._build_chain_result(context, parse_result)
        except Exception as e:
            logger.warning(f"LCEL router classification failed: {e}, falling back to heuristic")
            return self._invoke_via_heuristic(context)

    def _invoke_via_heuristic(self, context: ChainContext) -> ChainResult:
        """Heuristic-based classification: regex keyword matching."""
        query = context.query.lower()

        modality = self._classify_modality(query)
        role = self._classify_role(query)
        needs_react = self._classify_needs_react(query)
        confidence = 0.6  # heuristic confidence is moderate

        result = RouterClassificationResult(
            primary_role=role,
            modality=modality,
            needs_react=needs_react,
            confidence=confidence,
            routing_reason=f"Heuristic classification: modality={modality}, role={role}, needs_react={needs_react}",
        )

        return ChainResult(
            success=True,
            output=result,
            output_schema_name="RouterClassificationResult",
            parse_attempts=0,
            was_repaired=False,
        )

    def _classify_modality(self, query: str) -> ModalityType:
        for modality, keywords in MODALITY_KEYWORDS.items():
            for kw in keywords:
                if kw in query:
                    if modality == "multimodal":
                        return ModalityType.MULTIMODAL
                    return ModalityType(modality)
        return ModalityType.TEXT

    def _classify_role(self, query: str) -> AgentRole:
        for role, keywords in ROLE_KEYWORDS.items():
            for kw in keywords:
                if kw in query:
                    return AgentRole(role)
        return AgentRole.COORDINATOR

    def _classify_needs_react(self, query: str) -> bool:
        for kw in REACT_KEYWORDS:
            if kw in query.lower():
                return True
        return False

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
                output_schema_name="RouterClassificationResult",
                parse_attempts=parse_result.repair_attempts,
                was_repaired=parse_result.was_repaired,
                repair_log=parse_result.repair_log,
                metadata={"original_raw": parse_result.original_raw},
            )
        else:
            logger.warning("Router classification parse failed, falling back to heuristic")
            return self._invoke_via_heuristic(context)


def create_router_parser(
    repair_config: Optional[ParserRepairConfig] = None,
) -> StructuredOutputParser:
    """Create a StructuredOutputParser for RouterClassificationResult."""
    return StructuredOutputParser(
        target_schema=RouterClassificationResult,
        repair_config=repair_config or ParserRepairConfig(),
    )