"""把 NexaSight 暴露为 OpenAI 兼容服务端 (供 Spring AI / Dify / 任意 OpenAI SDK 消费).

实现 minimal viable 端点集合 (Spring AI 1.0 ``OpenAiChatModel`` 跑通所需):

- ``GET  /v1/models``                  虚拟模型清单
- ``POST /v1/chat/completions``        阻塞/流式; ``model`` 决定走哪一个虚拟模型
- ``POST /v1/embeddings``              占位 (随机向量, 仅用于联调; 真实实现接 DashScope text-embedding-v3)

鉴权: 简单 ``Authorization: Bearer <SPRING_AI_API_KEY>``; 没设环境变量则不校验.

可用 ``uvicorn app.adapters.openai_compat:app --host 0.0.0.0 --port 8000`` 启动.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from typing import Any, Dict, List, Optional

try:
    from fastapi import Depends, FastAPI, Header, HTTPException
    from fastapi.responses import StreamingResponse
    from pydantic import BaseModel, Field
except ImportError:  # pragma: no cover — runtime hint only
    raise SystemExit(
        "fastapi is required for adapters.openai_compat; install via `pip install fastapi uvicorn`",
    )

from app.core.models.dashscope_provider import DashScopeProvider
from app.core.models.mock_provider import MockProvider
from app.core.models.schemas import ModelRequest


# --- schemas ---------------------------------------------------------------
class ChatMessage(BaseModel):
    role: str
    content: Any  # str | list[dict] for multimodal


class ChatRequest(BaseModel):
    model: str = "qwen-plus-via-nexasight"
    messages: List[ChatMessage]
    stream: bool = False
    temperature: float = 0.3
    max_tokens: int = 1024
    user: Optional[str] = None


class EmbeddingRequest(BaseModel):
    model: str = "text-embedding-v3-via-nexasight"
    input: Any  # str | list[str]


# --- app ------------------------------------------------------------------
app = FastAPI(title="NexaSight OpenAI-compatible Bridge", version="1.0.0")

_PROVIDER: Optional[object] = None


def _get_provider():
    global _PROVIDER
    if _PROVIDER is None:
        try:
            _PROVIDER = DashScopeProvider()
        except Exception:
            _PROVIDER = MockProvider()
    return _PROVIDER


def _list_virtual_models() -> List[str]:
    raw = os.getenv(
        "SPRING_AI_BRIDGE_MODELS",
        "qwen-plus-via-nexasight,qwen-vl-max-via-nexasight,deepseek-chat-via-nexasight",
    )
    return [m.strip() for m in raw.split(",") if m.strip()]


def _check_auth(authorization: Optional[str]) -> None:
    expected = os.getenv("SPRING_AI_API_KEY")
    if not expected:
        return  # auth disabled
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    if token != expected:
        raise HTTPException(status_code=401, detail="Invalid bearer token")


# --- endpoints ------------------------------------------------------------
@app.get("/v1/models")
def list_models(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    _check_auth(authorization)
    now = int(time.time())
    return {
        "object": "list",
        "data": [
            {"id": m, "object": "model", "created": now, "owned_by": "nexasight"}
            for m in _list_virtual_models()
        ],
    }


@app.post("/v1/chat/completions")
def chat_completions(
    request: ChatRequest,
    authorization: Optional[str] = Header(default=None),
):
    _check_auth(authorization)
    provider = _get_provider()
    model_req = ModelRequest(
        messages=[{"role": m.role, "content": _flatten_content(m.content)} for m in request.messages],
        temperature=request.temperature,
        max_tokens=request.max_tokens,
    )
    if request.stream:
        return StreamingResponse(
            _streaming_iterator(provider, model_req, model=request.model),
            media_type="text/event-stream",
        )
    resp = provider.generate_text(model_req)
    completion_id = f"chatcmpl-{uuid.uuid4().hex[:24]}"
    return {
        "id": completion_id,
        "object": "chat.completion",
        "created": int(time.time()),
        "model": request.model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": resp.content},
                "finish_reason": "stop",
            }
        ],
        "usage": resp.usage or {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    }


@app.post("/v1/embeddings")
def embeddings(req: EmbeddingRequest, authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    _check_auth(authorization)
    inputs = req.input if isinstance(req.input, list) else [req.input]
    # NOTE: 占位实现; 生产环境应接 DashScope text-embedding-v3
    import hashlib

    data = []
    for i, txt in enumerate(inputs):
        h = hashlib.sha256(str(txt).encode("utf-8")).digest()
        vec = [((b - 128) / 128.0) for b in h[:32]]
        data.append({"object": "embedding", "embedding": vec, "index": i})
    return {
        "object": "list",
        "data": data,
        "model": req.model,
        "usage": {"prompt_tokens": sum(len(str(t)) for t in inputs), "total_tokens": 0},
    }


# --- helpers -------------------------------------------------------------
def _flatten_content(content: Any) -> str:
    """Spring AI 在 vision 模式下会传 [{"type":"text","text":"..."}, {"type":"image_url",...}] 数组,
    这里仅取文本段, 多模态走 understand_image (未来扩展点)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        chunks: List[str] = []
        for part in content:
            if isinstance(part, dict):
                if part.get("type") == "text":
                    chunks.append(str(part.get("text", "")))
                elif part.get("type") == "image_url":
                    url = part.get("image_url", {}).get("url", "")
                    chunks.append(f"[image:{url}]")
        return "\n".join(chunks)
    return str(content)


def _streaming_iterator(provider, model_req: ModelRequest, *, model: str):
    """SSE 流式响应: 当前 provider 不支持原生流式时按整段切片回放, 仍符合 OpenAI 协议."""
    completion_id = f"chatcmpl-{uuid.uuid4().hex[:24]}"
    created = int(time.time())
    first_chunk = {
        "id": completion_id,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model,
        "choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}],
    }
    yield f"data: {json.dumps(first_chunk, ensure_ascii=False)}\n\n"
    try:
        resp = provider.generate_text(model_req)
        content = resp.content
    except Exception as exc:  # noqa: BLE001
        err = {"error": {"message": str(exc), "type": "provider_error"}}
        yield f"data: {json.dumps(err)}\n\n"
        yield "data: [DONE]\n\n"
        return
    # 简单按 256 字符切片
    step = 256
    for i in range(0, len(content), step):
        chunk = {
            "id": completion_id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model,
            "choices": [{"index": 0, "delta": {"content": content[i : i + step]}, "finish_reason": None}],
        }
        yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
    final = {
        "id": completion_id,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model,
        "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
    }
    yield f"data: {json.dumps(final, ensure_ascii=False)}\n\n"
    yield "data: [DONE]\n\n"
