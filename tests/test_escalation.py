from app.escalation import close_escalation, open_escalation
from app.limits import check_and_count
from app.models import Dialog, Escalation


def test_limit_blocks_after_threshold(session, school):
    school.monthly_limit = 2
    assert check_and_count(session, school) is True
    assert check_and_count(session, school) is True
    assert check_and_count(session, school) is False


def test_limit_resets_next_month(session, school):
    school.monthly_limit = 1
    school.period = "2020-01"
    school.questions_used = 5
    assert check_and_count(session, school) is True
    assert school.questions_used == 1


def test_escalation_lifecycle(session, school):
    dialog = Dialog(school_id=school.id, telegram_user_id=1, question="вопрос")
    session.add(dialog)
    session.flush()

    esc = open_escalation(session, school.id, dialog.id)
    assert esc.status == "open"

    close_escalation(session, esc.id)
    assert session.get(Escalation, esc.id).status == "closed"
    assert session.get(Escalation, esc.id).closed_at is not None
