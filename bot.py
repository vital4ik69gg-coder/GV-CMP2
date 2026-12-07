"""Бот Game Vault. Заявки отправляет сам сайт, бот отвечает за /start, кнопки и статусы заявок.

Установка: pip install aiogram
Настройка: создайте файл .env рядом с bot.py (или задайте переменные окружения):
  BOT_TOKEN=...
  ADMIN_IDS=
  SITE_URL=https://gv-cmp2.store
  OTHER_SITE=https://gv-market.store/   (необязательно)
Запуск: python bot.py
"""
import asyncio
import os
import sys

from aiogram import Bot, Dispatcher, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    MenuButtonWebApp,
    Message,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SITE = "https://gv-cmp2.store"


def load_dotenv(path: str = os.path.join(BASE_DIR, ".env")) -> None:
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
                val = val[1:-1]
            os.environ.setdefault(key, val)


load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
_raw_admins = os.getenv("ADMIN_IDS") or os.getenv("ADMIN_ID") or ""
ADMIN_IDS = {
    int(x) for x in _raw_admins.replace(";", ",").split(",") if x.strip().isdigit()
}
SITE = os.getenv("SITE_URL", "").strip().rstrip("/") or DEFAULT_SITE
OTHER_SITE = os.getenv("OTHER_SITE", "https://gv-market.store/").strip()

dp = Dispatcher()


def app(tab: str = "") -> WebAppInfo:
    suffix = f"?tab={tab}" if tab else ""
    return WebAppInfo(url=f"{SITE}/{suffix}")


def reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        resize_keyboard=True,
        keyboard=[
            [
                KeyboardButton(text="🚗 Авто за золото", web_app=app("gold")),
                KeyboardButton(text="💎 Донат авто", web_app=app("don")),
            ],
            [
                KeyboardButton(text="💰 Валюта", web_app=app("cur")),
                KeyboardButton(text="🔧 Тюнинг — 15 ₴", web_app=app("gold")),
            ],
            [KeyboardButton(text="🌐 Другие игры")],
        ],
    )


@dp.message(CommandStart(), F.chat.type == "private")
async def start(m: Message):
    await m.answer("👋 Приветствую в <b>Game Vault</b>!", parse_mode="HTML", reply_markup=reply_keyboard())
    rows = [[InlineKeyboardButton(text="ОТКРЫТЬ ВЕБ", web_app=app())]]
    if OTHER_SITE:
        rows.append([InlineKeyboardButton(text="ОТКРЫТЬ САЙТ", url=OTHER_SITE)])
    await m.answer(
        "В <b>Game Vault</b> можно купить для Car Parking Multiplayer 2:\n\n"
        "— 🚗 машины за золото\n— 💎 донат машины\n— 💰 игровую валюту\n— 🔧 тюнинг (15 ₴ отдельно, +5 ₴ к машине)\n\n"
        "🎁 Скидка −20% за подписку на канал, −50% если ваш друг подписался на канал "
        "(скидки не суммируются). ID друга можно узнать командой /id.\n\n"
        "Выберите товар кнопкой внизу, укажите ID в игре и оформите заявку. Пароль от аккаунта не нужен.",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


@dp.message(Command("id"), F.chat.type == "private")
async def my_id(m: Message):
    if not m.from_user:
        return
    await m.answer(
        f"Ваш Telegram ID: <code>{m.from_user.id}</code>\n"
        "Отправьте его другу, чтобы он смог использовать скидку 50%: "
        "он вводит этот номер в магазине. Сначала нужно подписаться на канал.",
        parse_mode="HTML",
    )


@dp.message(F.text == "🌐 Другие игры", F.chat.type == "private")
async def other(m: Message):
    if not OTHER_SITE:
        return await m.answer("Скоро здесь появится сайт с валютой и аккаунтами.")
    await m.answer(
        "Валюта и аккаунты PUBG, Roblox, Fortnite и других игр:",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="ОТКРЫТЬ САЙТ", url=OTHER_SITE)]]
        ),
    )


@dp.callback_query(F.data.startswith("st:"))
async def status(c: CallbackQuery):
    if not c.from_user or c.from_user.id not in ADMIN_IDS:
        return await c.answer("Нет доступа", show_alert=True)
    if not isinstance(c.message, Message):
        return await c.answer("Сообщение недоступно", show_alert=True)

    label = "оплачено ✅" if c.data == "st:paid" else "выдано 🚚"
    is_photo = bool(c.message.photo)
    raw = (c.message.caption if is_photo else c.message.text) or ""
    new_line = f"Статус: {label}"

    if raw:
        lines = raw.split("\n")
        if lines[-1] == new_line:
            return await c.answer("Статус уже установлен")
        prefix = "\n".join(lines[:-1]) + ("\n" if len(lines) > 1 else "")
        cutoff = len(prefix.encode("utf-16-le")) // 2
        lines[-1] = new_line
        body = "\n".join(lines)
    else:
        cutoff = 0
        body = new_line

    src_entities = (c.message.caption_entities if is_photo else c.message.entities) or []
    entities = [e for e in src_entities if e.offset + e.length <= cutoff]

    try:
        if is_photo:
            await c.message.edit_caption(
                caption=body,
                caption_entities=entities or None,
                reply_markup=c.message.reply_markup,
            )
        else:
            await c.message.edit_text(
                body,
                entities=entities or None,
                reply_markup=c.message.reply_markup,
            )
    except TelegramBadRequest as e:
        if "message is not modified" in str(e).lower():
            return await c.answer("Статус уже установлен")
        raise

    await c.answer("Обновлено")


async def main():
    if not BOT_TOKEN:
        print("Ошибка: не задан BOT_TOKEN (добавьте его в .env или переменные окружения).", file=sys.stderr)
        sys.exit(1)
    if not ADMIN_IDS:
        print("Предупреждение: ADMIN_IDS не задан — кнопки статуса не будут работать.", file=sys.stderr)

    async with Bot(BOT_TOKEN) as bot:
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="КУПИТЬ", web_app=app()))
        await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass