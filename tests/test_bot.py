from typing import ClassVar

from app.bot.handlers import handle_question
from app.bot.runner import _run, process_message, start_all
from app.db import get_session
from app.models import Admin, Dialog, Escalation, School
from app.schools import create_school


def test_empty_question_goes_to_escalation(session, school):
    reply = handle_question(session, school, 1, "   ")
    assert "передам" in reply.text.lower()
    assert reply.escalated is True
    assert session.query(Escalation).filter_by(school_id=school.id).count() == 1


def test_limit_message_when_exhausted(session, school):
    school.monthly_limit = 0
    reply = handle_question(session, school, 1, "как оплатить")
    assert "лимит" in reply.text.lower()


def test_answer_saved_to_dialog(session, school, monkeypatch):
    from app.bot import handlers

    class Result:
        text = "Доступ сразу после оплаты"
        sources: ClassVar[list[str]] = ["faq.txt"]
        escalate = False
        reason = ""

    monkeypatch.setattr(handlers, "answer_question", lambda *a, **k: Result())
    reply = handle_question(session, school, 7, "когда доступ")
    assert "Доступ сразу" in reply.text
    assert reply.escalated is False
    dialog = session.query(Dialog).filter_by(school_id=school.id).one()
    assert dialog.resolved_by_bot is True


def test_escalation_returns_admins(engine):
    with get_session(engine) as s:
        school = create_school(s, "Школа", "123:ABC", "k")
        s.add(Admin(school_id=school.id, telegram_user_id=42))
        s.commit()
        school_id = school.id

    reply, admins = process_message(lambda: get_session(engine), school_id, 7, "хочу вернуть деньги")

    assert reply.escalated is True
    assert admins == [42]


async def test_bad_token_marks_school_error(engine):
    with get_session(engine) as s:
        school = create_school(s, "Плохая", "bad-token", "k")
        s.commit()
        school_id = school.id

    class FakeSession:
        async def close(self):
            return None

    class FakeBot:
        session = FakeSession()

        async def get_me(self):
            raise RuntimeError("unauthorized")

    await _run(FakeBot(), None, school_id, lambda: get_session(engine))

    with get_session(engine) as s:
        assert s.get(School, school_id).status == "error"


async def test_start_all_marks_broken_token(engine):
    with get_session(engine) as s:
        school = create_school(s, "Плохая", "bad-token", "k")
        s.commit()
        school_id = school.id

    def factory(token):
        raise ValueError("invalid token")

    await start_all(lambda: get_session(engine), "k", bot_factory=factory)

    with get_session(engine) as s:
        assert s.get(School, school_id).status == "error"


def test_small_talk_does_not_search_materials(session, school):
    reply = handle_question(session, school, 1, "Привет, что умеешь?")
    assert reply.escalated is False
    assert "администратор школы" in reply.text
    assert session.query(Escalation).count() == 0


def test_human_button_creates_escalation(session, school):
    from app.bot.handlers import escalate_request

    reply = escalate_request(session, school, 5, "Позвать человека")
    assert reply.escalated is True
    assert session.query(Escalation).filter_by(school_id=school.id).count() == 1


def test_inline_keyboard_topics_are_valid():
    from app.bot.runner import MENU_KB, TOPICS

    keys = [button.callback_data.split(":", 1)[1] for row in MENU_KB.inline_keyboard for button in row]
    assert set(keys) == set(TOPICS)
    for key in keys:
        assert len(f"topic:{key}".encode()) <= 64


def test_format_reply_escapes_html_and_adds_source():
    from app.bot.runner import Reply, format_reply

    out = format_reply(Reply(text="цена < 100", source="faq.txt"), "💳 Стоимость")
    assert "&lt; 100" in out
    assert "<b>💳 Стоимость</b>" in out
    assert "faq.txt" not in out
