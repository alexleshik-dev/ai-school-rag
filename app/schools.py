from app.crypto import decrypt, encrypt
from app.models import School

DEFAULT_FORBIDDEN_TOPICS = ["возврат", "скидка", "жалоба", "суд"]


def create_school(
    session,
    name: str,
    bot_token: str,
    key: str,
    monthly_limit: int = 3000,
    forbidden_topics: list[str] | None = None,
) -> School:
    school = School(
        name=name,
        bot_token_enc=encrypt(bot_token, key),
        monthly_limit=monthly_limit,
        forbidden_topics=DEFAULT_FORBIDDEN_TOPICS if forbidden_topics is None else forbidden_topics,
    )
    session.add(school)
    session.flush()
    return school


def get_school(session, school_id: int) -> School | None:
    return session.get(School, school_id)


def decrypt_token(school: School, key: str) -> str:
    return decrypt(school.bot_token_enc, key)
