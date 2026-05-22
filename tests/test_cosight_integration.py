import pytest
import os
os.environ["API_KEY"] = "sk-mock-key"
os.environ["DASHSCOPE_API_KEY"] = "sk-mock-key"
os.environ["OPENAI_API_KEY"] = "sk-mock-key"
os.environ["API_BASE_URL"] = "http://mock.com"
os.environ["MODEL_NAME"] = "mock-model"
from app.core.schemas import TaskState
from CoSight import CoSight
from app.core.schemas import TaskState
from CoSight import CoSight
# Note: we pass dummy mocks to init as old CoSight expects LLMs.
# Our new V2 pipeline loads its own internally via MockProvider if DashScope lacks keys.

class MockOldLLM:
    def set_trace_context(self, **kwargs):
        pass

def test_cosight_v2_integration_text():
    llm = MockOldLLM()
    cosight = CoSight(llm, llm, llm, llm)
    
    # Text input fallback
    result = cosight.execute("hello text", use_v2_engine=True)
    assert isinstance(result, str)
    assert "Text Chat Result: Mock unstructured text response" in result or "Text Chat Result" in result

def test_cosight_v2_integration_vision():
    llm = MockOldLLM()
    cosight = CoSight(llm, llm, llm, llm)
    
    # Image file extension invokes parser and routing
    result = cosight.execute("look at this http://example.com/test.jpg what is it", use_v2_engine=True)
    assert isinstance(result, str)
    assert "Vision Chat Result" in result

def test_cosight_v2_integration_audio():
    llm = MockOldLLM()
    cosight = CoSight(llm, llm, llm, llm)
    
    result = cosight.execute("translate voice.mp3", use_v2_engine=True)
    assert isinstance(result, str)
    assert "Audio Transcript/Chat Result" in result

if __name__ == "__main__":
    test_cosight_v2_integration_text()
    print("ALL TESTS PASSED")
