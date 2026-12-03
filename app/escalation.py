from datetime import UTC, datetime

from app.models import Escalation


def open_escalation(session, school_id: int, dialog_id: int) -> Escalation:
    esc = Escalation(school_id=school_id, dialog_id=dialog_id, status="open")
    session.add(esc)
    session.flush()
    return esc


def close_escalation(session, escalation_id: int) -> None:
    esc = session.get(Escalation, escalation_id)
    if esc is None:
        return
    esc.status = "closed"
    esc.closed_at = datetime.now(UTC).replace(tzinfo=None)
    session.flush()
