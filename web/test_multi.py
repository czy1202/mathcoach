"""多 Agent 流式接口的离线测试。"""

import json

from fastapi.testclient import TestClient

import config
import web.app as web_app
from llm import StubClient
from multi_agent import MultiAgentResult

client = TestClient(web_app.app)


def test_multi_stream_returns_related_problems(monkeypatch, tmp_path):
    """多 Agent 模式下也要返回相关真题卡片。"""
    monkeypatch.setattr(config, "OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(web_app, "get_client", lambda: StubClient())
    monkeypatch.setattr(web_app, "TRACE_DIR", tmp_path)
    monkeypatch.setattr(web_app, "index_available", lambda: True)
    payload = json.dumps([
        {
            "id": "cmc-01-prelim-x-01",
            "source": "第1届 非数学类 初赛 第1题",
            "question": "一道相似的题",
            "knowledge_points": ["极限"],
            "score": 0.8,
        }
    ], ensure_ascii=False)
    monkeypatch.setattr(
        web_app, "search_past_problems", lambda query, k=3: payload
    )

    with client.stream(
        "POST",
        "/api/ask-multi",
        json={"question": "计算极限"},
    ) as response:
        assert response.status_code == 200
        text = "".join(response.iter_text())

    events = [
        json.loads(line[5:].strip())
        for line in text.splitlines()
        if line.startswith("data:")
    ]
    final = next(event for event in events if event.get("type") == "final")
    assert final["related_problems"][0]["source"] == "第1届 非数学类 初赛 第1题"


def test_multi_stream_with_stub(monkeypatch, tmp_path):
    """StubClient 也能跑完阶段流，并返回 final 事件。"""
    monkeypatch.setattr(config, "OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(web_app, "get_client", lambda: StubClient())
    monkeypatch.setattr(web_app, "TRACE_DIR", tmp_path)

    with client.stream(
        "POST",
        "/api/ask-multi",
        json={"question": "验证 (x+1)**2 与 x**2+2*x+1 是否等价"},
    ) as response:
        assert response.status_code == 200
        text = "".join(response.iter_text())

    events = []
    for line in text.splitlines():
        if line.startswith("data:"):
            events.append(json.loads(line[5:].strip()))

    assert events
    assert any(event.get("type") == "stage" for event in events)
    # Solver 的正文片段应实时推送，而不是等最后的 final
    assert any(event.get("type") == "delta" for event in events)
    assert any(event.get("type") == "final" for event in events)
    final = next(event for event in events if event.get("type") == "final")
    assert final["answer"]
    assert "display_answer" in final
    # 最终回答写入会话，步骤追问依赖这两个字段
    assert final["session_id"]
    assert final["turn_id"]


def test_multi_passes_session_history_to_orchestrator(monkeypatch, tmp_path):
    """手动追问后点详细过程，必须把会话历史交给多 Agent。"""
    monkeypatch.setattr(config, "OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(web_app, "get_client", lambda: StubClient())
    monkeypatch.setattr(web_app, "get_fast_client", lambda: StubClient())
    monkeypatch.setattr(web_app, "TRACE_DIR", tmp_path)

    first = client.post(
        "/api/ask",
        json={"question": "原题：求 1+1", "mode": "fast"},
    )
    assert first.status_code == 200
    session_id = first.json()["session_id"]

    captured: dict = {}

    class FakeOrchestrator:
        def __init__(self, *args, **kwargs):
            pass

        def run(self, question, cancel_event=None, history=None):
            captured["question"] = question
            captured["history"] = history
            return MultiAgentResult(answer="详细解答", elapsed=0.01)

    monkeypatch.setattr(web_app, "Orchestrator", FakeOrchestrator)
    with client.stream(
        "POST",
        "/api/ask-multi",
        json={"question": "为什么答案和之前不一样", "session_id": session_id},
    ) as response:
        assert response.status_code == 200
        text = "".join(response.iter_text())

    assert text
    assert captured["history"]
    assert any(
        "原题：求 1+1" in str(message.get("content", ""))
        for message in captured["history"]
    )
