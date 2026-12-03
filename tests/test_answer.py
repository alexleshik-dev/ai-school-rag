
import httpx

from app.rag import answer, search
from app.rag.search import ChunkHit


def hit(text: str) -> ChunkHit:
    return ChunkHit(chunk_id=1, text=text, score=0.9, filename="faq.txt")


def test_no_chunks_means_escalation(session, school, monkeypatch):
    monkeypatch.setattr(search, "search", lambda *a, **k: [])
    result = answer.answer_question(session, school.id, "как получить доступ", [])
    assert result.escalate is True
    assert result.reason == "no_context"


def test_forbidden_topic_escalates_even_with_context(session, school, monkeypatch):
    monkeypatch.setattr(search, "search", lambda *a, **k: [hit("возврат возможен в течение 14 дней")])
    monkeypatch.setattr(answer, "call_llm", lambda *a, **k: "Да, вернуть можно")
    result = answer.answer_question(session, school.id, "хочу вернуть деньги за курс", ["возврат"])
    assert result.escalate is True
    assert result.reason == "forbidden_topic"


def test_prompt_contains_only_retrieved_chunks(session, school, monkeypatch):
    monkeypatch.setattr(search, "search", lambda *a, **k: [hit("доступ открывается сразу после оплаты")])
    captured = {}

    def fake_llm(messages, **kwargs):
        captured["messages"] = messages
        return "Доступ открывается сразу после оплаты."

    monkeypatch.setattr(answer, "call_llm", fake_llm)
    result = answer.answer_question(session, school.id, "когда откроется доступ", [])

    joined = " ".join(m["content"] for m in captured["messages"])
    assert "ТОЛЬКО" in joined
    assert "доступ открывается сразу после оплаты" in joined
    assert result.escalate is False
    assert result.sources == ["faq.txt"]


def test_empty_question_escalates(session, school):
    result = answer.answer_question(session, school.id, "   ", [])
    assert result.escalate is True
    assert result.reason == "empty_question"


def test_llm_no_answer_escalates(session, school, monkeypatch):
    monkeypatch.setattr(search, "search", lambda *a, **k: [hit("что-то про курс")])
    monkeypatch.setattr(answer, "call_llm", lambda *a, **k: "NO_ANSWER")
    result = answer.answer_question(session, school.id, "какой длины уроки", [])
    assert result.escalate is True
    assert result.reason == "llm_no_answer"


def test_llm_failure_escalates(session, school, monkeypatch):
    monkeypatch.setattr(search, "search", lambda *a, **k: [hit("доступ 24/7")])

    def boom(*args, **kwargs):
        raise httpx.ConnectError("provider down")

    monkeypatch.setattr(answer, "call_llm", boom)
    result = answer.answer_question(session, school.id, "когда доступ", [])
    assert result.escalate is True
    assert result.reason == "llm_error"
