import io
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def engine(tmp_path):
    from app.db import init_db

    return init_db(str(tmp_path / "test.db"))


@pytest.fixture()
def session(engine):
    from app.db import get_session

    with get_session(engine) as s:
        yield s


@pytest.fixture()
def school(session):
    from app.models import School

    s = School(name="Школа", bot_token_enc="enc")
    session.add(s)
    session.commit()
    return s


@pytest.fixture()
def txt_bytes():
    return "Доступ к курсу 24/7. Оплата картой или переводом.".encode()


@pytest.fixture()
def pdf_without_text():
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()
