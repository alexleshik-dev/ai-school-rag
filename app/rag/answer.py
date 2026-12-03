import re
from dataclasses import dataclass, field

import httpx

from app.config import load_settings
from app.rag import search

SYSTEM_PROMPT = """Ты администратор онлайн-школы. Отвечай ТОЛЬКО по фрагментам материалов, которые даны ниже.
Не добавляй знания от себя, не придумывай цены, сроки и условия.
Если во фрагментах нет ответа, верни ровно NO_ANSWER.
Отвечай коротко, по-русски, дружелюбно."""


@dataclass
class AnswerResult:
    text: str
    sources: list[str] = field(default_factory=list)
    escalate: bool = False
    reason: str = ""


def call_llm(messages: list[dict], temperature: float = 0.2) -> str:
    settings = load_settings()
    response = httpx.post(
        f"{settings.llm_base_url.rstrip('/')}/chat/completions",
        headers={"Authorization": f"Bearer {settings.llm_api_key}"},
        json={"model": settings.llm_model, "messages": messages, "temperature": temperature},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"].strip()


SYNONYMS = {
    "возврат": ["возврат", "вернуть", "верн"],
    "скидка": ["скидк", "дешевле", "торг"],
    "жалоба": ["жалоб", "претенз", "недовол"],
    "суд": ["суд", "юрист"],
    "оплата": ["оплат", "перевод"],
}


def _matches(variant: str, lowered: str) -> bool:
    # короткие основы проверяем целым словом, иначе «суд» ловит «судя», а «иск» ловит «искать»
    if len(variant) <= 3:
        return re.search(rf"\b{re.escape(variant)}\b", lowered) is not None
    return variant in lowered


def _is_forbidden(question: str, topics: list[str]) -> bool:
    lowered = question.casefold()
    for topic in topics:
        if not topic:
            continue
        variants = SYNONYMS.get(topic.casefold(), [topic.casefold()])
        if any(_matches(variant, lowered) for variant in variants):
            return True
    return False


def answer_question(
    session,
    school_id: int,
    question: str,
    forbidden_topics: list[str] | None = None,
) -> AnswerResult:
    clean = (question or "").strip()
    if not clean:
        return AnswerResult(text="", escalate=True, reason="empty_question")

    if _is_forbidden(clean, forbidden_topics or []):
        return AnswerResult(text="", escalate=True, reason="forbidden_topic")

    settings = load_settings()
    hits = search.search(session, school_id, clean, top_k=settings.top_k)
    if not hits:
        return AnswerResult(text="", escalate=True, reason="no_context")

    context = "\n\n".join(f"[{hit.filename}] {hit.text}" for hit in hits)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Фрагменты материалов:\n{context}\n\nВопрос студента: {clean}"},
    ]
    try:
        reply = call_llm(messages).strip()
    except (httpx.HTTPError, KeyError, IndexError, ValueError):
        return AnswerResult(text="", escalate=True, reason="llm_error")
    if not reply or reply.startswith("NO_ANSWER"):
        return AnswerResult(text="", escalate=True, reason="llm_no_answer")

    return AnswerResult(text=reply, sources=[hits[0].filename], escalate=False)
