"""
Tests for Step 4: LCEL and ReAct Policy Layer
=============================================
"""
import pytest
from typing import Any
from unittest.mock import MagicMock

from langchain_core.language_models import BaseLanguageModel

from app.chains.parser import ParserResult
from app.chains.router import create_router_chain, RouteDecision
from app.chains.synthesis import create_synthesis_chain, FinalSynthesis
from app.reasoning.react import ReActAgentExecutor, ReActState, ReActStep

class MockLLM(BaseLanguageModel):
    """A mock LLM that returns a pre-configured string or sequence of strings."""
    response: Any = ""
    
    def _get_response(self) -> str:
        if isinstance(self.response, list):
            return self.response.pop(0) if self.response else ""
        return self.response

    def generate_prompt(self, prompts, stop=None, callbacks=None, **kwargs):
        from langchain_core.outputs import LLMResult, Generation
        return LLMResult(generations=[[Generation(text=self._get_response())]])

    async def agenerate_prompt(self, prompts, stop=None, callbacks=None, **kwargs):
        return self.generate_prompt(prompts, stop, callbacks, **kwargs)

    def predict(self, text: str, *, stop=None, **kwargs) -> str:
        return self._get_response()

    def invoke(self, input, config=None, **kwargs):
        # We return string for BaseLanguageModel mock to prevent AIMessage stringification issues
        return self._get_response()

    @property
    def _llm_type(self) -> str:
        return "mock"


def test_router_chain_success():
    llm = MockLLM()
    llm.response = '{"next_route": "team_dispatcher", "reasoning": "Needs collaboration", "confidence": 0.9}'
    
    chain = create_router_chain(llm)
    result = chain.invoke({"task_description": "Analyze this data together"})
    
    assert result.success is True
    assert isinstance(result.parsed_output, RouteDecision)
    assert result.parsed_output.next_route == "team_dispatcher"


def test_parser_repair_path():
    llm = MockLLM()
    # Malformed JSON (trailing comma) but parsable after repair
    llm.response = [
        """```json
{
  "executive_summary": "Sum",
  "detailed_report": "Rep",
  "unresolved_issues": [],
}
```""",
        """```json
{
  "executive_summary": "Sum",
  "detailed_report": "Rep",
  "unresolved_issues": []
}
```"""
    ]
    
    chain = create_synthesis_chain(llm)
    result = chain.invoke({"request": "test", "task_results": "none"})
    
    assert result.success is True
    assert result.was_repaired is True
    assert isinstance(result.parsed_output, FinalSynthesis)
    assert result.parsed_output.executive_summary == "Sum"


def test_react_single_loop_finish():
    llm = MockLLM()
    llm.response = '{"thought": "I know the answer", "action_type": "finish", "final_answer": "42"}'
    
    executor = ReActAgentExecutor(llm=llm, tools={})
    state = executor.run("What is 6x7?")
    
    assert state.finished is True
    assert state.final_output == "42"
    assert state.loop_count == 1
    assert "Thought: I know the answer" in state.scratchpad


def test_react_multi_loop_with_tool():
    llm = MockLLM()
    llm.response = [
        '{"thought": "Need to add", "action_type": "tool_call", "action_name": "add", "action_input": {"x": 2, "y": 2}}',
        '{"thought": "I see the result", "action_type": "finish", "final_answer": "4"}'
    ]
    
    executor = ReActAgentExecutor(llm=llm, tools={"add": lambda x, y: x + y})
    state = executor.run("2+2")
    
    assert state.finished is True
    assert state.loop_count == 2
    assert state.final_output == "4"


def test_react_tool_error_replanning():
    def broken_tool():
        raise ValueError("Tool crashed!")
        
    llm = MockLLM()
    llm.response = [
        '{"thought": "Call tool", "action_type": "tool_call", "action_name": "broken"}',
        '{"thought": "It crashed, aborting", "action_type": "finish", "final_answer": "error"}'
    ]
    
    executor = ReActAgentExecutor(llm=llm, tools={"broken": broken_tool})
    state = executor.run("test")
    
    assert state.loop_count == 2
    assert any("Observation: Error executing broken: Tool crashed!" in msg for msg in state.scratchpad)


def test_react_parser_failure_path():
    llm = MockLLM()
    llm.response = "invalid json"
    
    executor = ReActAgentExecutor(llm=llm, tools={}, max_loops=2)
    state = executor.run("test")
    
    assert state.finished is False
    assert state.loop_count == 2 # Hit max loops
    assert state.error == "Max loops reached without finishing."
    assert any("System Error: The previous output was malformed JSON" in msg for msg in state.scratchpad)
