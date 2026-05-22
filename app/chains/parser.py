"""
app/chains/parser.py
====================
Structured output parser + repair mechanism.
Ensures LLM output conforms to target schema — no free-text pollution downstream.

Design:
- StructuredOutputParser: parse LLM raw output into Pydantic model
- ParserRepairConfig: configuration for repair attempts (regex extraction, JSON cleanup, retry)
- ParserResult: carries parsed output + metadata (was_repaired, repair_log)
- create_parser_for_schema: factory function for quick parser creation

Constraints:
- Strictly control structured output
- Never pass raw free text to downstream nodes
- Repair path is explicit and logged, not silent
"""
from __future__ import annotations

import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Type, Union

from pydantic import BaseModel, Field, ValidationError

from langchain_core.runnables import RunnableLambda

from app.core.exceptions import SchemaValidationError

logger = logging.getLogger(__name__)


class ParserRepairConfig(BaseModel):
    """Configuration for structured output parser repair attempts."""
    max_repair_attempts: int = Field(default=3, ge=1, description="Maximum repair attempts before giving up")
    strip_code_block_markers: bool = Field(default=True, description="Strip ```json ... ``` markers")
    extract_json_from_text: bool = Field(default=True, description="Try to find JSON embedded in free text")
    fix_trailing_commas: bool = Field(default=True, description="Remove trailing commas before closing braces")
    fix_single_quotes: bool = Field(default=True, description="Replace single quotes with double quotes in JSON")
    retry_with_explicit_format_on_failure: bool = Field(default=True, description="Re-prompt with explicit format instruction on parse failure")
    log_repairs: bool = Field(default=True, description="Log all repair attempts for observability")


class ParserResult(BaseModel):
    """Result of parsing + repair process."""
    success: bool = Field(default=True)
    parsed_output: Optional[Any] = None
    was_repaired: bool = Field(default=False)
    repair_attempts: int = Field(default=0)
    repair_log: List[str] = Field(default_factory=list)
    original_raw: Optional[str] = None
    final_cleaned: Optional[str] = None
    error: Optional[str] = None


class StructuredOutputParser:
    """
    Parse LLM raw output into a target Pydantic BaseModel.
    Includes multi-step repair mechanism for common LLM output malformations.

    Repair pipeline:
    1. Direct parse (fast path)
    2. Strip code block markers (```json ... ```)
    3. Extract JSON from surrounding text (regex)
    4. Fix trailing commas
    5. Fix single quotes -> double quotes
    6. If all fail: return ParserResult with success=False + original_raw

    This parser is NEVER silent — all repair attempts are logged.
    """

    def __init__(
        self,
        target_schema: Type[BaseModel],
        repair_config: Optional[ParserRepairConfig] = None,
    ):
        self._target_schema = target_schema
        self._repair_config = repair_config or ParserRepairConfig()

    @property
    def target_schema(self) -> Type[BaseModel]:
        return self._target_schema

    @property
    def repair_config(self) -> ParserRepairConfig:
        return self._repair_config

    def parse(self, raw_output: str) -> ParserResult:
        """
        Main entry point: parse raw LLM output into structured result.
        """
        if not raw_output or not raw_output.strip():
            return ParserResult(
                success=False,
                original_raw=raw_output,
                error="Empty or null raw output",
            )

        result = ParserResult(original_raw=raw_output)
        text = raw_output.strip()

        # Step 1: Direct parse (fast path)
        direct = self._try_direct_parse(text)
        if direct is not None:
            result.parsed_output = direct
            result.final_cleaned = text
            result.success = True
            return result

        # Step 2-N: Repair pipeline
        for attempt_num in range(1, self._repair_config.max_repair_attempts + 1):
            cleaned = self._apply_repairs(text, attempt_num)
            parsed = self._try_direct_parse(cleaned)
            if parsed is not None:
                result.parsed_output = parsed
                result.was_repaired = True
                result.repair_attempts = attempt_num
                result.final_cleaned = cleaned
                result.success = True
                repair_desc = f"Attempt {attempt_num}: repaired and parsed successfully"
                result.repair_log.append(repair_desc)
                if self._repair_config.log_repairs:
                    logger.info(f"Parser repair: {repair_desc}")
                return result

            result.repair_log.append(f"Attempt {attempt_num}: repair failed, still invalid")

        result.success = False
        result.error = f"Failed to parse after {self._repair_config.max_repair_attempts} repair attempts"
        result.final_cleaned = text
        if self._repair_config.log_repairs:
            logger.warning(f"Parser repair exhausted: {result.error}")
        return result

    def _try_direct_parse(self, text: str) -> Optional[BaseModel]:
        """Try to parse text directly into target Pydantic model."""
        try:
            data = json.loads(text)
            return self._target_schema.model_validate(data)
        except (json.JSONDecodeError, ValidationError) as e:
            print(f"\n[DEBUG] _try_direct_parse failed: {e}\nTEXT: {repr(text)}")
            return None

    def _apply_repairs(self, text: str, attempt: int) -> str:
        """Apply repair transformations based on attempt number."""
        cleaned = text

        if attempt >= 1 and self._repair_config.strip_code_block_markers:
            cleaned = self._strip_code_blocks(cleaned)

        if attempt >= 1 and self._repair_config.extract_json_from_text:
            extracted = self._extract_json_from_text(cleaned)
            if extracted:
                cleaned = extracted

        if attempt >= 2 and self._repair_config.fix_trailing_commas:
            cleaned = self._fix_trailing_commas(cleaned)

        if attempt >= 2 and self._repair_config.fix_single_quotes:
            cleaned = self._fix_single_quotes(cleaned)

        return cleaned

    def _strip_code_blocks(self, text: str) -> str:
        """Strip ```json ... ``` or ``` ... ``` markers."""
        pattern = r"```(?:json)?\s*\n?(.*?)\n?```"
        match = re.search(pattern, text, re.DOTALL)
        if match:
            return match.group(1).strip()
        return text

    def _extract_json_from_text(self, text: str) -> Optional[str]:
        """Extract JSON object or array from surrounding text using regex."""
        # Try to find a JSON object
        obj_pattern = r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}"
        match = re.search(obj_pattern, text, re.DOTALL)
        if match:
            candidate = match.group(0)
            try:
                parsed = json.loads(candidate)
                if isinstance(parsed, dict):
                    return candidate
            except json.JSONDecodeError:
                pass

        # Try to find a JSON array
        arr_pattern = r"\[[^\[\]]*(?:\[[^\[\]]*\][^\[\]]*)*\]"
        match = re.search(arr_pattern, text, re.DOTALL)
        if match:
            candidate = match.group(0)
            try:
                parsed = json.loads(candidate)
                if isinstance(parsed, list) and len(parsed) > 0: # avoid extracting random empty lists like []
                    return candidate
            except json.JSONDecodeError:
                pass

        return None

    def _fix_trailing_commas(self, text: str) -> str:
        """Remove trailing commas before closing braces/brackets."""
        text = re.sub(r",\s*}", "}", text)
        text = re.sub(r",\s*\]", "]", text)
        return text

    def _fix_single_quotes(self, text: str) -> str:
        """Replace single-quoted keys/values with double quotes (rough heuristic)."""
        # Only replace single quotes that look like JSON string delimiters
        # This is a rough heuristic — not perfect, but handles common cases
        text = re.sub(r"'([^']*)'(\s*:)", r'"\1"\2', text)
        text = re.sub(r":\s*'([^']*)'", r': "\1"', text)
        return text

    def as_runnable(self) -> RunnableLambda:
        """
        Wrap this parser as a LCEL RunnableLambda for use in chain composition.
        """
        def _parse_fn(raw: Any) -> ParserResult:
            if hasattr(raw, "content") and isinstance(raw.content, str):
                raw_str = raw.content
            else:
                raw_str = raw if isinstance(raw, str) else str(raw)
            return self.parse(raw_str)

        return RunnableLambda(_parse_fn)


def create_parser_for_schema(
    schema: Type[BaseModel],
    repair_config: Optional[ParserRepairConfig] = None,
) -> StructuredOutputParser:
    """Factory: create a StructuredOutputParser for a given Pydantic schema."""
    return StructuredOutputParser(
        target_schema=schema,
        repair_config=repair_config or ParserRepairConfig(),
    )