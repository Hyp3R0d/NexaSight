"""
app/chains/base.py
==================
LCEL Integration Layer: Factory for creating composable chains.

Design:
- Exposes `create_structured_chain` which pipes:
  PromptTemplate | LLM | StructuredOutputParser.as_runnable()
- Inherently supports batch / ainvoke / stream (via Langchain LCEL interface).
"""
from typing import Any, Dict, Optional, Type

from langchain_core.language_models import BaseLanguageModel
from langchain_core.prompts import BasePromptTemplate
from langchain_core.runnables import RunnableSerializable, RunnableConfig
from pydantic import BaseModel

from app.chains.parser import create_parser_for_schema, ParserRepairConfig

def create_structured_chain(
    prompt: BasePromptTemplate,
    llm: BaseLanguageModel,
    output_schema: Type[BaseModel],
    repair_config: Optional[ParserRepairConfig] = None,
) -> RunnableSerializable[Dict[str, Any], Any]:
    """
    Creates an LCEL chain: Prompt -> LLM -> Parser (with repair).
    The parser ensures that downstream nodes only receive validated Pydantic models.
    """
    parser = create_parser_for_schema(output_schema, repair_config)
    
    # LCEL Composition: Prompt -> LLM -> Parser
    # The output of LLM (AIMessage or string) goes into parser.as_runnable()
    chain = prompt | llm | parser.as_runnable()
    
    return chain