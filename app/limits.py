from datetime import UTC, datetime

from app.models import School


def check_and_count(session, school: School) -> bool:
    period = datetime.now(UTC).strftime("%Y-%m")
    if school.period != period:
        school.period = period
        school.questions_used = 0
    if school.questions_used >= school.monthly_limit:
        session.flush()
        return False
    school.questions_used += 1
    session.flush()
    return True
