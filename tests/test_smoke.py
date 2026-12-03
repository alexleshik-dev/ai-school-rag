from fastapi.testclient import TestClient

from app.config import Settings
from app.main import build_app


def test_health(engine):
    client = TestClient(build_app(engine, Settings(admin_token="t")))
    assert client.get("/health").json() == {"ok": True}
