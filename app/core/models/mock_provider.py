import json
from typing import List
from app.core.models.base_provider import BaseModelProvider
from app.core.models.schemas import ModelRequest, ModelResponse
from app.core.exceptions import ToolExecutionError

class MockProvider(BaseModelProvider):
    """Deterministic Mock Provider for unit testing model pathways."""
    
    def __init__(self, should_fail=False, timeout_simulation=False):
        self.should_fail = should_fail
        self.timeout_simulation = timeout_simulation

    def _simulate_behavior(self):
        if self.timeout_simulation:
            raise ToolExecutionError("Mock Timeout Exception")
        if self.should_fail:
            raise ToolExecutionError("Mock Forced Failure")

    def generate_text(self, request: ModelRequest) -> ModelResponse:
        self._simulate_behavior()
        return ModelResponse(content="Mock unstructured text response", raw_response={})

    def understand_image(self, request: ModelRequest, image_paths: List[str]) -> ModelResponse:
        return ModelResponse(content="Mock image evaluation.", raw_response={})
        
    def understand_video(self, request: ModelRequest, video_paths: List[str]) -> ModelResponse:
        return ModelResponse(content="Mock video evaluation.", raw_response={})
        
    def understand_audio(self, request: ModelRequest, audio_paths: List[str]) -> ModelResponse:
        return ModelResponse(content="Mock audio transcript.", raw_response={})
