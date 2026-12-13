"""整页多题切分与 /api/ask-paper-stream 的测试。"""

import json

from fastapi.testclient import TestClient

import config
import web.app as web_app
from web.question_split import split_questions


EXAM = """一、填空题（本题共5小题，每小题5分，共计25分）
1. 设 f(x)=ln(1+e^{sin x})，求 f^{(2027)}(0)=________；
2. 求积分 ∫_1^{+∞} ln(1+1/x)/(1+x^2) dx=________；
3. 求极限 lim_{n→∞} Σ_{i=1}^n ∫_i^n i/(n^3+t^3) dt=________；
4. 设 f(x) 在 [1,+∞) 上连续，且满足 2x f(x^2)=f(x)+1/x，则 ∫_2^4 f(x)dx=________；
5. 级数 Σ_{n=0}^∞ (-1)^n (1/(4n+1)+1/(4n+3)) 的和为________。
二、（10分）求 lim_{n→∞} ∫_π^{2π} |sin nx+cos nx|/x dx。
三、（10分）计算 ∫∫_D (1-x^3 y^2)/(y+2√(1-x^2))^2 dxdy。
四、（10分）求幂级数 Σ_{n=0}^∞ (-1)^n(n+1)/(2n+1) x^{2n} 的收敛域及和函数 S(x)。
"""


def test_split_whole_exam():
    parts = split_questions(EXAM)
    assert [part.number for part in parts] == list(range(1, 9))
    assert "f^{(2027)}" in parts[0].question
    assert "幂级数" in parts[-1].question
    # 栏目名“一、填空题”不能单独变成一道题
    assert all("填空题（本题共" not in part.question for part in parts)


def test_single_question_stays_single():
    assert split_questions("求极限 lim_{x→0} sin x / x") == []


def test_parenthesized_subparts_are_not_split():
    text = """设 f(x) 满足：
（1）f(0)=1；
（2）f'(0)=2。
求 f(x)。"""
    assert split_questions(text) == []


def test_chinese_numbered_questions():
    text = """一、求极限 lim_{x→0} sin x/x。
二、计算 ∫_0^1 x^2 dx。
三、证明 f(x)=x 在 [0,1] 连续。"""
    parts = split_questions(text)
    assert [part.number for part in parts] == [1, 2, 3]


def test_page_footer_is_removed():
    text = """1. 第一题内容足够长。
2. 第二题内容足够长。
第 2 页（共 9 页）"""
    parts = split_questions(text)
    assert len(parts) == 2
    assert "第 2 页" not in parts[-1].question


def test_ask_paper_stream(monkeypatch):
    calls = []

    def fake_ask(req, on_token=None, cancel_event=None):
        calls.append((req.question, req.mode))
        return web_app.AskResponse(
            answer=f"答案：{req.question[:4]}",
            display_answer=f"答案：{req.question[:4]}",
            session_id=f"s{len(calls)}",
            turn=1,
        )

    monkeypatch.setattr(web_app, "_ask_request", fake_ask)
    client = TestClient(web_app.app)
    text = "1. 第一道题的内容。\n2. 第二道题的内容。"
    response = client.post(
        "/api/ask-paper-stream",
        json={"question": text, "mode": "fast"},
    )
    assert response.status_code == 200
    events = [
        json.loads(line[5:].strip())
        for line in response.text.splitlines()
        if line.startswith("data:")
    ]
    start = [event for event in events if event.get("type") == "start"][0]
    assert [item["number"] for item in start["items"]] == [1, 2]
    done = [event for event in events if event.get("type") == "done"][0]
    assert done["total"] == 2
    assert [part["number"] for part in done["parts"]] == [1, 2]
    assert len(calls) == 2
    assert calls[0][0].startswith("第 1 题：")
    assert calls[1][0].startswith("第 2 题：")
    assert all(mode == "fast" for _, mode in calls)


def test_ask_paper_stream_shares_cancel_event(monkeypatch):
    events = []

    def fake_ask(req, on_token=None, cancel_event=None):
        events.append(cancel_event)
        return web_app.AskResponse(
            answer="ok",
            display_answer="ok",
            session_id=f"c{len(events)}",
        )

    monkeypatch.setattr(web_app, "_ask_request", fake_ask)
    client = TestClient(web_app.app)
    response = client.post(
        "/api/ask-paper-stream",
        json={
            "question": "1. 第一道题内容。\n2. 第二道题内容。",
            "request_id": "group-cancel-test",
        },
    )
    assert response.status_code == 200
    assert len(events) == 2
    assert events[0] is not None
    assert events[0] is events[1]


def test_ask_paper_stream_rejects_too_many_questions(monkeypatch):
    monkeypatch.setattr(config, "OPENAI_API_KEY", "sk-test")
    client = TestClient(web_app.app)
    text = "\n".join(f"{i}. 第 {i} 道题的内容。" for i in range(1, 22))
    response = client.post("/api/ask-paper-stream", json={"question": text})
    assert response.status_code == 400
    assert "最多识别" in response.json()["detail"]
