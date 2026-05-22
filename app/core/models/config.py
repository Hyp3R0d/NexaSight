import os
from pydantic import BaseModel, Field

class ModelConfig(BaseModel):
    dashscope_api_key: str = Field(default="")
    default_text_model: str = Field(default="qwen-plus")
    default_vlm_model: str = Field(default="qwen-vl-plus")
    default_audio_model: str = Field(default="qwen-audio-turbo")

def get_model_config() -> ModelConfig:
    """Load configuration strictly relying on DASHSCOPE_API_KEY environment variable."""
    # Dashscope strictly requires DASHSCOPE_API_KEY, though it can also read from `dashscope.api_key`
    api_key = os.getenv("DASHSCOPE_API_KEY") or os.getenv("API_KEY") or ""
    return ModelConfig(dashscope_api_key=api_key)
