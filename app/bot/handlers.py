import re
from dataclasses import dataclass

from app.escalation import open_escalation
from app.limits import check_and_count
from app.models import Dialog
from app.rag.answer import answer_question

ESCALATE_TEXT = "Передам ваш вопрос администратору, он ответит здесь же."
LIMIT_TEXT = "Лимит вопросов на этот месяц исчерпан. Передам вопрос администратору."
WELCOME_TEXT = (
    "Я администратор школы и отвечаю по материалам курса. "
    "Спроси про доступ, оплату, программу, домашние задания, сертификат или дипломный проект."
)

SMALL_TALK_RE = re.compile(
    r"^(привет|здравствуй|добрый (день|вечер)|хай|hello|что (ты )?умеешь|кто ты|как дела|спасибо|благодарю)"
)


@dataclass
class Reply:
    text: str
    escalated: bool = False
    source: str = ""


def handle_question(session, school, telegram_user_id: int, text: str) -> Reply:
    question = (text or "").strip()
    dialog = Dialog(school_id=school.id, telegram_user_id=telegram_user_id, question=question)
    session.add(dialog)
    session.flush()

    if not question:
        return _escalate(session, school, dialog)

    if SMALL_TALK_RE.match(question.casefold()):
        dialog.answer = WELCOME_TEXT
        dialog.resolved_by_bot = True
        return Reply(text=WELCOME_TEXT)

    if not check_and_count(session, school):
        dialog.answer = LIMIT_TEXT
        open_escalation(session, school.id, dialog.id)
        return Reply(text=LIMIT_TEXT, escalated=True)

    result = answer_question(session, school.id, question, school.forbidden_topics or [])
    if result.escalate:
        return _escalate(session, school, dialog)

    dialog.answer = result.text
    dialog.source = ", ".join(result.sources)
    dialog.resolved_by_bot = True
    return Reply(text=result.text, source=dialog.source)


def _escalate(session, school, dialog: Dialog) -> Reply:
    dialog.answer = ESCALATE_TEXT
    open_escalation(session, school.id, dialog.id)
    return Reply(text=ESCALATE_TEXT, escalated=True)


def escalate_request(session, school, telegram_user_id: int, text: str) -> Reply:
    question = (text or "").strip() or "Просьба позвать человека"
    dialog = Dialog(school_id=school.id, telegram_user_id=telegram_user_id, question=question)
    session.add(dialog)
    session.flush()
    return _escalate(session, school, dialog)
