from sqlalchemy import inspect

from app.db import init_db


def test_schema_has_school_id_everywhere(tmp_path):
    engine = init_db(str(tmp_path / "t.db"))
    insp = inspect(engine)
    for table in ("documents", "chunks", "dialogs", "escalations", "admins"):
        cols = {c["name"] for c in insp.get_columns(table)}
        assert "school_id" in cols, table


def test_school_defaults(tmp_path):
    from app.db import get_session
    from app.models import School

    engine = init_db(str(tmp_path / "t2.db"))
    with get_session(engine) as s:
        school = School(name="Школа", bot_token_enc="enc")
        s.add(school)
        s.commit()
        s.refresh(school)
        assert school.status == "active"
        assert school.monthly_limit == 3000
        assert school.forbidden_topics == []
