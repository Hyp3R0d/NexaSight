from app.core.exceptions import ToolExecutionError
from app.core.models.base_provider import BaseModelProvider
from app.core.models.schemas import ModelRequest, ModelResponse
from typing import List

class ChaosInjectorProvider(BaseModelProvider):
    """
    Simulates destructive environment conditions for chaos testing.
    """
    def __init__(self, mode: str):
        self.mode = mode
        
    def _inject(self):
        if self.mode == "timeout":
            raise TimeoutError("Simulated Chaos Timeout")
        elif self.mode == "empty":
            return ModelResponse(content="", raw_response={})
            
    def generate_text(self, request: ModelRequest) -> ModelResponse:
        res = self._inject()
        return res if res else ModelResponse(content="default", raw_response={})

    def understand_image(self, request: ModelRequest, image_paths: List[str]) -> ModelResponse:
        res = self._inject()
        return res if res else ModelResponse(content="default", raw_response={})

    def understand_video(self, request: ModelRequest, video_paths: List[str]) -> ModelResponse:
        res = self._inject()
        return res if res else ModelResponse(content="default", raw_response={})

    def understand_audio(self, request: ModelRequest, audio_paths: List[str]) -> ModelResponse:
        res = self._inject()
        return res if res else ModelResponse(content="default", raw_response={})
