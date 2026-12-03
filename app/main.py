import asyncio
import getpass
import sys
from pathlib import Path

from app.api.main import create_app
from app.config import load_settings
from app.db import get_session, init_db

TOKEN_FILES = [Path("/root/bot_token.txt"), Path("bot_token.txt"), Path(".bot_token")]


def build_app(engine, settings=None):
    return create_app(engine, settings or load_settings())


def _require_secrets(settings) -> None:
    if settings.secret_key == "dev-secret" or settings.admin_token == "dev-admin":
        raise SystemExit("задай SCHOOLBOT_SECRET и SCHOOLBOT_ADMIN_TOKEN в окружении")


def run_api() -> None:
    import uvicorn

    settings = load_settings()
    _require_secrets(settings)
    engine = init_db(settings.db_path)
    uvicorn.run(build_app(engine, settings), host="127.0.0.1", port=8081)


def run_bot() -> None:
    from app.bot.runner import start_all

    settings = load_settings()
    _require_secrets(settings)
    engine = init_db(settings.db_path)

    async def serve() -> None:
        tasks = await start_all(lambda: get_session(engine), settings.secret_key)
        if not tasks:
            raise SystemExit("нет активных школ, сначала добавь школу командой school")
        await asyncio.gather(*tasks)

    asyncio.run(serve())


def _read_bot_token() -> str:
    for path in TOKEN_FILES:
        if not path.exists():
            continue
        for line in reversed(path.read_text(encoding="utf-8").splitlines()):
            line = line.strip()
            if line and not line.startswith("#"):
                return line
    if not sys.stdin.isatty():
        raise SystemExit("нет токена: положи его в /root/bot_token.txt")
    return getpass.getpass("Токен бота: ").strip()


def run_create_school(name: str, token: str) -> None:
    from app.schools import create_school

    settings = load_settings()
    engine = init_db(settings.db_path)
    with get_session(engine) as session:
        school = create_school(session, name, token, settings.secret_key)
        print(f"school_id={school.id}")


def run_add_admin(school_id: int, telegram_user_id: int) -> None:
    from app.models import Admin, School

    settings = load_settings()
    engine = init_db(settings.db_path)
    with get_session(engine) as session:
        if session.get(School, school_id) is None:
            raise SystemExit(f"нет школы {school_id}")
        session.add(Admin(school_id=school_id, telegram_user_id=telegram_user_id))
    print("админ добавлен")


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else "api"
    if command == "api":
        run_api()
    elif command == "bot":
        run_bot()
    elif command == "school":
        if len(sys.argv) < 3:
            raise SystemExit('usage: python -m app.main school "Название"')
        run_create_school(sys.argv[2], _read_bot_token())
    elif command == "admin":
        if len(sys.argv) < 4:
            raise SystemExit("usage: python -m app.main admin <school_id> <telegram_user_id>")
        run_add_admin(int(sys.argv[2]), int(sys.argv[3]))
    else:
        raise SystemExit("usage: python -m app.main [api|bot|school|admin]")


if __name__ == "__main__":
    main()
