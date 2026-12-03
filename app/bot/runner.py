import asyncio
import logging
from html import escape

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart
from aiogram.types import (
    BotCommand,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)

from app.bot.handlers import Reply, escalate_request, handle_question
from app.models import Admin, School
from app.schools import decrypt_token

logger = logging.getLogger(__name__)

TOPICS = {
    "price": ("💳 Стоимость", "Сколько стоит курс?"),
    "access": ("🔑 Доступ и оплата", "Как получить доступ после оплаты?"),
    "program": ("📚 Программа", "Расскажи про программу курса"),
    "homework": ("📝 Домашки", "Какие домашки и дедлайны?"),
    "cert": ("🎓 Сертификат", "Как получить сертификат?"),
    "human": ("🙋 Позвать человека", None),
}

MENU_KB = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text=TOPICS["price"][0], callback_data="topic:price"),
            InlineKeyboardButton(text=TOPICS["access"][0], callback_data="topic:access"),
        ],
        [
            InlineKeyboardButton(text=TOPICS["program"][0], callback_data="topic:program"),
            InlineKeyboardButton(text=TOPICS["homework"][0], callback_data="topic:homework"),
        ],
        [InlineKeyboardButton(text=TOPICS["cert"][0], callback_data="topic:cert")],
        [InlineKeyboardButton(text=TOPICS["human"][0], callback_data="topic:human")],
    ]
)

AFTER_KB = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="🙋 Позвать человека", callback_data="topic:human"),
            InlineKeyboardButton(text="📚 Другая тема", callback_data="menu"),
        ]
    ]
)

# нижняя клавиатура только навигация, темы живут в inline
NAV_KB = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="📚 Темы"), KeyboardButton(text="🙋 Человек")]],
    resize_keyboard=True,
)

COMMANDS = [
    BotCommand(command="start", description="Начать"),
    BotCommand(command="help", description="Как пользоваться"),
]


def _default_bot(token: str):
    return Bot(token=token)


def format_reply(reply: Reply, title: str = "") -> str:
    parts = []
    if title:
        parts.append(f"<b>{escape(title)}</b>")
    parts.append(escape(reply.text))
    return "\n\n".join(parts)


def welcome(first_name: str) -> str:
    return (
        f"👋 <b>Привет, {escape(first_name)}!</b>\n\n"
        "Я администратор школы «Агенты и автоматизация». Отвечаю по материалам курса: "
        "доступ и оплата, программа, домашки, сертификат.\n\n"
        "Выбери тему ниже или просто напиши вопрос."
    )


def process_message(session_factory, school_id: int, telegram_user_id: int, text: str):
    with session_factory() as session:
        school = session.get(School, school_id)
        reply: Reply = handle_question(session, school, telegram_user_id, text)
        admins = [
            admin.telegram_user_id
            for admin in session.query(Admin).filter_by(school_id=school_id).all()
        ]
    return reply, admins


def process_human_request(session_factory, school_id: int, telegram_user_id: int, text: str):
    with session_factory() as session:
        school = session.get(School, school_id)
        reply: Reply = escalate_request(session, school, telegram_user_id, text)
        admins = [
            admin.telegram_user_id
            for admin in session.query(Admin).filter_by(school_id=school_id).all()
        ]
    return reply, admins


async def _notify_admins(bot, user_id: int, admins: list[int], school_id: int, text: str) -> None:
    for admin_id in admins:
        try:
            await bot.send_message(admin_id, f"🙋 Вопрос без ответа от {user_id}:\n{text}")
        except Exception:  # noqa: BLE001 — админ мог заблокировать бота
            logger.warning("не смог уведомить админа %s школы %s", admin_id, school_id)


def build_dispatcher(session_factory, school_id: int) -> Dispatcher:
    router = Router()

    @router.message(CommandStart())
    async def on_start(message: Message) -> None:
        if message.from_user is None:
            return
        await message.answer(
            welcome(message.from_user.first_name), reply_markup=NAV_KB, parse_mode="HTML"
        )
        await message.answer("Частые темы:", reply_markup=MENU_KB)

    @router.message(F.text == "📚 Темы")
    async def on_topics(message: Message) -> None:
        await message.answer("Выбери тему:", reply_markup=MENU_KB)

    @router.callback_query(F.data == "menu")
    async def on_menu(callback: CallbackQuery) -> None:
        if callback.message is not None:
            await callback.message.answer("Выбери тему:", reply_markup=MENU_KB)
        await callback.answer()

    @router.callback_query(F.data.startswith("topic:"))
    async def on_topic(callback: CallbackQuery) -> None:
        if callback.message is None or callback.from_user is None:
            await callback.answer("Сообщение устарело, напиши вопрос текстом")
            return
        key = (callback.data or "").split(":", 1)[1]
        label, question = TOPICS.get(key, (None, None))
        if label is None:
            await callback.answer("Не знаю такую тему")
            return
        if question is None:
            reply, admins = process_human_request(
                session_factory, school_id, callback.from_user.id, label
            )
            title = ""
        else:
            reply, admins = process_message(
                session_factory, school_id, callback.from_user.id, question
            )
            title = label
        await callback.message.answer(
            format_reply(reply, title), reply_markup=AFTER_KB, parse_mode="HTML"
        )
        if reply.escalated:
            await _notify_admins(
                callback.bot, callback.from_user.id, admins, school_id, question or label
            )
        await callback.answer()

    @router.message(F.text.in_({"🙋 Человек", "🙋 Позвать человека"}))
    async def on_human(message: Message) -> None:
        if message.from_user is None or message.bot is None:
            return
        reply, admins = process_human_request(
            session_factory, school_id, message.from_user.id, "Позвать человека"
        )
        await message.answer(format_reply(reply), reply_markup=NAV_KB, parse_mode="HTML")
        await _notify_admins(
            message.bot, message.from_user.id, admins, school_id, "просит позвать человека"
        )

    @router.message(F.text.startswith("/"))
    async def on_command(message: Message) -> None:
        if message.from_user is None:
            return
        await message.answer(welcome(message.from_user.first_name), reply_markup=NAV_KB, parse_mode="HTML")
        await message.answer("Частые темы:", reply_markup=MENU_KB)

    @router.message()
    async def on_message(message: Message) -> None:
        if message.from_user is None or message.bot is None:
            return
        text = message.text or ""
        reply, admins = process_message(
            session_factory, school_id, message.from_user.id, text
        )
        await message.answer(format_reply(reply), reply_markup=AFTER_KB, parse_mode="HTML")
        if reply.escalated:
            await _notify_admins(message.bot, message.from_user.id, admins, school_id, text)

    dispatcher = Dispatcher()
    dispatcher.include_router(router)
    return dispatcher


async def _run(bot, dispatcher, school_id: int, session_factory) -> None:
    try:
        await bot.get_me()
    except Exception:
        logger.exception("бот школы %s не стартовал", school_id)
        with session_factory() as session:
            school = session.get(School, school_id)
            if school is not None:
                school.status = "error"
        await bot.session.close()
        return
    try:
        await bot.set_my_commands(COMMANDS)
    except Exception:  # noqa: BLE001 — меню команд не критично для работы
        logger.warning("не смог обновить меню команд школы %s", school_id)
    await dispatcher.start_polling(bot)


async def start_all(session_factory, key: str, bot_factory=None) -> list[asyncio.Task]:
    factory = bot_factory or _default_bot
    tasks: list[asyncio.Task] = []
    with session_factory() as session:
        schools = session.query(School).filter_by(status="active").all()
        for school in schools:
            try:
                bot = factory(decrypt_token(school, key))
            except Exception:  # noqa: BLE001 — любая ошибка старта бота помечает школу
                school.status = "error"
                continue
            dispatcher = build_dispatcher(session_factory, school.id)
            tasks.append(asyncio.create_task(_run(bot, dispatcher, school.id, session_factory)))
    return tasks
