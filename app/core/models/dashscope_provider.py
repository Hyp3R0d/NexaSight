import logging
from typing import List, Dict, Any

try:
    import dashscope
    from dashscope import Generation, MultiModalConversation
    from dashscope.api_entities.dashscope_response import GenerationResponse
    DASHSCOPE_AVAILABLE = True
except ImportError:
    DASHSCOPE_AVAILABLE = False

from retry import retry
from app.core.exceptions import ToolExecutionError
from app.core.models.base_provider import BaseModelProvider
from app.core.models.schemas import ModelRequest, ModelResponse
from app.core.models.config import get_model_config

logger = logging.getLogger(__name__)

class DashScopeProvider(BaseModelProvider):
    """DashScope Model Provider with timeouts, retries, and error routing."""

    def __init__(self):
        if not DASHSCOPE_AVAILABLE:
            raise ToolExecutionError("dashscope module is not installed. Please pip install dashscope.")
        
        self.config = get_model_config()
        if not self.config.dashscope_api_key:
            raise ToolExecutionError("Environment variable DASHSCOPE_API_KEY is missing.")
            
        dashscope.api_key = self.config.dashscope_api_key

    def _normalize_messages(self, request: ModelRequest) -> List[Dict[str, Any]]:
        messages = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.extend(request.messages)
        return messages

    @retry(tries=3, delay=1, exceptions=Exception)
    def generate_text(self, request: ModelRequest) -> ModelResponse:
        logger.info(f"Generating text with model {self.config.default_text_model}")
        messages = self._normalize_messages(request)
        
        try:
            response = Generation.call(
                model=self.config.default_text_model,
                messages=messages,
                result_format='message',
                temperature=request.temperature,
                max_tokens=request.max_tokens
            )
            
            if response.status_code == 200:
                content = response.output.choices[0]['message']['content']
                usage = response.usage if hasattr(response, 'usage') else {}
                return ModelResponse(content=content, raw_response=dict(response), usage=dict(usage))
            else:
                logger.error(f"DashScope API failed: {response.code} - {response.message}")
                raise ToolExecutionError(f"DashScope error: {response.message}")
                
        except Exception as e:
            logger.error(f"Text generation exception: {str(e)}")
            raise ToolExecutionError(f"Failed to generate text using DashScope: {str(e)}")

    @retry(tries=3, delay=1, exceptions=Exception)
    def understand_image(self, request: ModelRequest, image_urls_or_paths: List[str]) -> ModelResponse:
        logger.info(f"Understanding images with {self.config.default_vlm_model}")
        # Build multipart messages
        contents = []
        for img in image_urls_or_paths:
            contents.append({"image": img})
        
        user_text = " ".join([m.get("content", "") for m in request.messages if m.get("role") == "user"])
        if user_text:
            contents.append({"text": user_text})
            
        messages = [{"role": "user", "content": contents}]
        
        try:
            response = MultiModalConversation.call(
                model=self.config.default_vlm_model,
                messages=messages,
                temperature=request.temperature
            )
            
            if response.status_code == 200:
                content = response.output.choices[0]['message']['content'][0]['text']
                usage = dict(response.usage) if hasattr(response, 'usage') else {}
                return ModelResponse(content=content, raw_response=dict(response), usage=usage)
            else:
                raise ToolExecutionError(f"VLM DashScope error: {response.message}")
        except Exception as e:
            raise ToolExecutionError(f"Failed to understand image: {str(e)}")

    def understand_audio(self, request: ModelRequest, audio_urls_or_paths: List[str]) -> ModelResponse:
        # Implementation is very similar to image
        contents = []
        for aud in audio_urls_or_paths:
            contents.append({"audio": aud})
            
        user_text = " ".join([m.get("content", "") for m in request.messages if m.get("role") == "user"])
        if user_text:
            contents.append({"text": user_text})
            
        messages = [{"role": "user", "content": contents}]
        
        try:
            response = MultiModalConversation.call(
                model=self.config.default_audio_model,
                messages=messages
            )
            if response.status_code == 200:
                content = response.output.choices[0]['message']['content'][0]['text']
                return ModelResponse(content=content, raw_response=dict(response), usage={})
            else:
                raise ToolExecutionError(f"Audio DashScope error: {response.message}")
        except Exception as e:
            raise ToolExecutionError(f"Failed to understand audio: {str(e)}")

    def understand_video(self, request: ModelRequest, video_urls_or_paths: List[str]) -> ModelResponse:
        import os
        
        contents = []
        for vid in video_urls_or_paths:
            # Force file URI for local paths if not HTTP
            if os.path.exists(vid) and not vid.startswith("file://") and not vid.startswith("http"):
                vid_uri = "file://" + vid.replace("\\", "/")
            else:
                vid_uri = vid
            contents.append({"video": vid_uri})
            
        user_text = " ".join([m.get("content", "") for m in request.messages if m.get("role") == "user"])
        if user_text:
            contents.append({"text": user_text})
            
        messages = [{"role": "user", "content": contents}]
        
        try:
            # Optional SSL override if needed during hackathons
            import ssl
            ssl_ctx = ssl.create_default_context()
            ssl_ctx.check_hostname = False
            ssl_ctx.verify_mode = ssl.CERT_NONE
            
            response = MultiModalConversation.call(
                model=self.config.default_vlm_model,
                messages=messages,
                temperature=request.temperature
            )
            
            if response.status_code == 200:
                content = response.output.choices[0]['message']['content'][0]['text']
                usage = dict(response.usage) if hasattr(response, 'usage') else {}
                return ModelResponse(content=content, raw_response=dict(response), usage=usage)
            else:
                raise ToolExecutionError(f"Video DashScope error: {response.message}")
        except Exception as e:
            raise ToolExecutionError(f"Failed to understand video: {str(e)}")
