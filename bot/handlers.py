"""Telegram conversation handlers."""
from __future__ import annotations

import asyncio
import logging
import tempfile
from pathlib import Path

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import (
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

from .generators.kursach import build_kursach_zip
from .generators.praktika import build_praktika_zip

logger = logging.getLogger(__name__)

ASK_KURSACH_TOPIC, ASK_FIO, ASK_PRAKTIKA_TOPIC = range(3)

WELCOME = (
    "Привет, напиши мне:\n\n"
    "🎓 *Тема курсовой* — делаю 3 диаграммы в XML, БД, презентацию, "
    "документацию и консольное приложение под тему\n\n"
    "👤 *Твоё ФИО* — чтобы вставить во все документации .docx\n\n"
    "🛠 *Тема практики* — придумываешь сам, сделаю УП ПМ 01 и УП ПМ 02\n\n"
    "Сначала пришли *тему курсовой*."
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(WELCOME, parse_mode="Markdown")
    return ASK_KURSACH_TOPIC


async def handle_kursach_topic(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = (update.message.text or "").strip()
    if not text or len(text) < 3:
        await update.message.reply_text("Слишком короткая тема, попробуй ещё раз.")
        return ASK_KURSACH_TOPIC
    context.user_data["kursach_topic"] = text
    await update.message.reply_text(
        "Принял тему курсовой ✓\nТеперь пришли *своё ФИО полностью* (например: «Иванов Иван Иванович»).",
        parse_mode="Markdown",
    )
    return ASK_FIO


async def handle_fio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = (update.message.text or "").strip()
    parts = text.split()
    if len(parts) < 2:
        await update.message.reply_text(
            "Нужны минимум фамилия и имя (лучше — ФИО полностью). Попробуй ещё раз."
        )
        return ASK_FIO
    context.user_data["fio"] = text
    await update.message.reply_text(
        "ФИО принято ✓\nТеперь пришли *тему учебной/производственной практики*.",
        parse_mode="Markdown",
    )
    return ASK_PRAKTIKA_TOPIC


async def handle_praktika_topic(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> int:
    text = (update.message.text or "").strip()
    if not text or len(text) < 3:
        await update.message.reply_text("Слишком короткая тема практики, попробуй ещё раз.")
        return ASK_PRAKTIKA_TOPIC
    context.user_data["praktika_topic"] = text

    kursach_topic = context.user_data["kursach_topic"]
    fio = context.user_data["fio"]
    praktika_topic = text

    await update.message.reply_text(
        "Все данные собрал! Начинаю генерацию — займёт пару минут. "
        "Не уходи далеко, скоро всё пришлю 🤖"
    )

    chat_id = update.effective_chat.id

    # Run kursach + praktika generation in background to not block the handler
    asyncio.create_task(
        _run_generation(
            context=context,
            chat_id=chat_id,
            kursach_topic=kursach_topic,
            fio=fio,
            praktika_topic=praktika_topic,
        )
    )

    return ConversationHandler.END


async def _run_generation(
    *,
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    kursach_topic: str,
    fio: str,
    praktika_topic: str,
) -> None:
    bot = context.bot
    try:
        await bot.send_chat_action(chat_id=chat_id, action=ChatAction.UPLOAD_DOCUMENT)
        await bot.send_message(
            chat_id=chat_id,
            text="🛠 Генерирую материалы курсовой (БД, диаграммы, документация, презентация, приложение)…",
        )
        with tempfile.TemporaryDirectory(prefix="botyan_") as tmpdir:
            work_dir = Path(tmpdir)
            kursach_zip = await asyncio.to_thread(
                build_kursach_zip,
                topic=kursach_topic,
                fio=fio,
                work_dir=work_dir,
            )
            await bot.send_chat_action(chat_id=chat_id, action=ChatAction.UPLOAD_DOCUMENT)
            with open(kursach_zip, "rb") as f:
                await bot.send_document(
                    chat_id=chat_id,
                    document=f,
                    filename=kursach_zip.name,
                    caption=(
                        f"📚 Курсовая по теме «{kursach_topic}»\n"
                        f"Внутри: диаграммы, БД, документация, презентация, "
                        f"консольное приложение."
                    ),
                )

            await bot.send_message(
                chat_id=chat_id,
                text="🛠 Теперь генерирую отчёты по практике (УП ПМ.01 и УП ПМ.02)…",
            )
            praktika_zip = await asyncio.to_thread(
                build_praktika_zip,
                topic=praktika_topic,
                fio=fio,
                work_dir=work_dir,
            )
            await bot.send_chat_action(chat_id=chat_id, action=ChatAction.UPLOAD_DOCUMENT)
            with open(praktika_zip, "rb") as f:
                await bot.send_document(
                    chat_id=chat_id,
                    document=f,
                    filename=praktika_zip.name,
                    caption=(
                        f"🛠 Практика по теме «{praktika_topic}»\n"
                        f"Внутри: УП ПМ.01 и УП ПМ.02 + приложения."
                    ),
                )

            await bot.send_message(
                chat_id=chat_id,
                text=(
                    "Готово ✅\n\n"
                    "Если хочешь сгенерировать ещё — нажми /start.\n"
                    "Удачной защиты!"
                ),
            )
    except Exception as exc:
        logger.exception("Generation failed: %s", exc)
        try:
            await bot.send_message(
                chat_id=chat_id,
                text=(
                    "⚠️ Что-то пошло не так при генерации. "
                    f"Ошибка: {exc}\n\n"
                    "Попробуй ещё раз через /start."
                ),
            )
        except Exception:
            logger.exception("Failed to notify user of error")


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    await update.message.reply_text("Окей, отменил. Когда захочешь — пиши /start.")
    return ConversationHandler.END


def build_handlers() -> list:
    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            ASK_KURSACH_TOPIC: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_kursach_topic)
            ],
            ASK_FIO: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_fio)
            ],
            ASK_PRAKTIKA_TOPIC: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_praktika_topic)
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True,
    )

    async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        await update.message.reply_text(
            "Я генерирую курсовую и отчёты по практике под твою тему.\n"
            "Команды:\n"
            "/start — начать заново\n"
            "/cancel — отменить текущий ввод\n"
            "/help — эта справка"
        )

    return [conv, CommandHandler("help", help_cmd)]
