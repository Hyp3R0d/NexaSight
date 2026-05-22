from abc import ABC, abstractmethod
from typing import List, Optional
from .schemas import ModelRequest, ModelResponse

class BaseModelProvider(ABC):
    """Unified interface for all Modalities via LLM/VLM providers."""

    @abstractmethod
    def generate_text(self, request: ModelRequest) -> ModelResponse:
        """Process plain text context."""
        pass

    @abstractmethod
    def understand_image(self, request: ModelRequest, image_urls_or_paths: List[str]) -> ModelResponse:
        """Process images with accompanying text context."""
        pass

    @abstractmethod
    def understand_audio(self, request: ModelRequest, audio_urls_or_paths: List[str]) -> ModelResponse:
        """Process audio with accompanying text context."""
        pass

    @abstractmethod
    def understand_video(self, request: ModelRequest, video_urls_or_paths: List[str]) -> ModelResponse:
        """Process video fragments with accompanying text context."""
        pass
