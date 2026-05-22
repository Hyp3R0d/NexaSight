"""校验 OpenAI 兼容端点 + Dify Webhook 在 mock provider 下端到端能跑."""
from __future__ import annotations

import os

import pytest


@pytest.fixture(autouse=True)
def _disable_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    """关闭 bearer 校验, 同时强制 MockProvider 避免触发真实 DashScope 调用."""
    monkeypatch.delenv("SPRING_AI_API_KEY", raising=False)
    monkeypatch.delenv("DIFY_WEBHOOK_TOKEN", raising=False)
    monkeypatch.delenv("DASHSCOPE_API_KEY", raising=False)


def test_openai_compat_list_and_chat() -> None:
    fastapi = pytest.importorskip("fastapi.testclient")
    from app.adapters import openai_compat

    # 关键: 重置缓存的 provider, 让它重新挑选 (MockProvider).
    openai_compat._PROVIDER = None  # type: ignore[attr-defined]
    client = fastapi.TestClient(openai_compat.app)

    r = client.get("/v1/models")
    assert r.status_code == 200
    body = r.json()
    assert body["object"] == "list" and body["data"], body

    r = client.post(
        "/v1/chat/completions",
        json={"model": body["data"][0]["id"], "messages": [{"role": "user", "content": "ping"}]},
    )
    assert r.status_code == 200, r.text
    completion = r.json()
    assert completion["object"] == "chat.completion"
    assert completion["choices"][0]["message"]["role"] == "assistant"


def test_openai_compat_embeddings_deterministic() -> None:
    fastapi = pytest.importorskip("fastapi.testclient")
    from app.adapters import openai_compat

    client = fastapi.TestClient(openai_compat.app)
    r = client.post("/v1/embeddings", json={"input": ["foo", "bar"]})
    assert r.status_code == 200
    body = r.json()
    assert len(body["data"]) == 2
    assert len(body["data"][0]["embedding"]) == 32


def test_dify_webhook_returns_answer() -> None:
    fastapi = pytest.importorskip("fastapi.testclient")
    from app.adapters import dify_webhook

    client = fastapi.TestClient(dify_webhook.app)
    r = client.post("/dify/run", json={"inputs": {"query": "say hi"}})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["data"]["status"] == "succeeded"
    assert "answer" in body["data"]["outputs"]


def test_dify_webhook_rejects_missing_query() -> None:
    fastapi = pytest.importorskip("fastapi.testclient")
    from app.adapters import dify_webhook

    client = fastapi.TestClient(dify_webhook.app)
    r = client.post("/dify/run", json={"inputs": {}})
    assert r.status_code == 400
