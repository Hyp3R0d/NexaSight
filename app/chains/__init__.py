"""
app/chains — LCEL Composable Chain Layer
=========================================
Provides prompt -> model -> parser composable expression chains.
Supports batch / async / stream-friendly design at the interface level.

Two reusable chains:
- RouterClassificationChain: classifies request modality and routing intent
- SynthesisChain: aggregates multi-agent outputs into structured reports

Constraints:
- LCEL is a composition layer, NOT the overall runtime
- Strictly control structured output — no free text polluting downstream
"""
from app.chains.base import create_structured_chain
from app.chains.router import create_router_chain
from app.chains.synthesis import create_synthesis_chain
from app.chains.parser import (
    StructuredOutputParser,
    ParserRepairConfig,
    ParserResult,
    create_parser_for_schema,
)

__all__ = [
    "create_structured_chain",
    "create_router_chain",
    "create_synthesis_chain",
    "StructuredOutputParser",
    "ParserRepairConfig",
    "ParserResult",
    "create_parser_for_schema",
]