import pytest
import os
from app.core.exceptions import ToolExecutionError
from app.core.models.schemas import ModelRequest
from app.core.models.mock_provider import MockProvider

def test_mock_provider_success():
    provider = MockProvider()
    req = ModelRequest(messages=[{"role": "user", "content": "hello"}])
    res = provider.generate_text(req)
    assert res.content == "Mock unstructured text response"

def test_mock_provider_timeout_failure():
    provider = MockProvider(timeout_simulation=True)
    req = ModelRequest(messages=[{"role": "user", "content": "hello"}])
    with pytest.raises(ToolExecutionError) as exc:
        provider.generate_text(req)
    assert "Timeout" in str(exc.value)

def test_dashscope_missing_env_key():
    # temporarily purge key
    old_key = os.environ.get("DASHSCOPE_API_KEY")
    old_api = os.environ.get("API_KEY")
    if "DASHSCOPE_API_KEY" in os.environ:
        del os.environ["DASHSCOPE_API_KEY"]
    if "API_KEY" in os.environ:
        del os.environ["API_KEY"]
        
    try:
        from app.core.models.dashscope_provider import DashScopeProvider
        with pytest.raises(ToolExecutionError) as e:
            provider = DashScopeProvider()
        assert "DASHSCOPE_API_KEY is missing" in str(e.value)
    finally:
        if old_key is not None: os.environ["DASHSCOPE_API_KEY"] = old_key
        if old_api is not None: os.environ["API_KEY"] = old_api
