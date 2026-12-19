import asyncio
import datetime
import functools
import logging
import time
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.error import BadRequest
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    Defaults,
    MessageHandler,
    filters,
)

import config
import metrics
import texts
from alerts import AlertManager

logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("monitor")

CFG = config.load()
TZ = ZoneInfo(CFG.timezone)
HEARTBEAT = Path("/tmp/heartbeat")
ALERTS = AlertManager(CFG.alert_cooldown, {"cpu": CFG.cpu_consecutive})
STRANGERS = {}

MENU = InlineKeyboardMarkup([
    [InlineKeyboardButton("📊 Status", callback_data="status"),
     InlineKeyboardButton("💾 Disk", callback_data="disk")],
    [InlineKeyboardButton("🔝 Top", callback_data="top"),
     InlineKeyboardButton("🌐 Şəbəkə", callback_data="net")],
    [InlineKeyboardButton("🔔 Xəbərdarlıqlar", callback_data="alerts"),
     InlineKeyboardButton("🔄 Yenilə", callback_data="status")],
])


def beat():
    HEARTBEAT.touch()


async def send_all(bot, text):
    for chat_id in CFG.alert_ids:
        try:
            await bot.send_message(chat_id, text)
        except Exception:
            log.exception("Mesaj göndərilmədi: %s", chat_id)


async def report_stranger(update, context):
    user = update.effective_user
    if user is None:
        return
    log.warning("İcazəsiz istifadəçi: id=%s username=%s", user.id, user.username)
    now = time.time()
    if now - STRANGERS.get(user.id, 0) < 3600:
        return
    STRANGERS[user.id] = now
    name = escape(user.full_name or "")
    await send_all(context.bot, f"🚫 İcazəsiz cəhd: {name} (@{escape(user.username or '-')}, id <code>{user.id}</code>)")


def authorized(func):
    @functools.wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        if user is None or user.id not in CFG.allowed_ids:
            await report_stranger(update, context)
            return
        return await func(update, context)
    return wrapper


async def build(section):
    now = time.time()
    if section == "status":
        s = await asyncio.to_thread(metrics.snapshot, CFG.disk_paths, CFG.host_root)
        return texts.status(s, CFG)
    if section == "disk":
        d = await asyncio.to_thread(metrics.disks, CFG.disk_paths, CFG.host_root)
        return texts.disks(d, CFG)
    if section == "top":
        rows = await asyncio.to_thread(metrics.top_processes)
        return texts.top(rows)
    if section == "net":
        return texts.network(metrics.network(), metrics.swap())
    if section == "alerts":
        return texts.alert_settings(CFG, ALERTS, now)
    return texts.HELP


async def reply(update, section):
    try:
        text = await build(section)
    except Exception:
        log.exception("Məlumat toplanmadı: %s", section)
        text = "❗ Məlumatı toplamaq alınmadı, bir az sonra yenidən yoxlayın."
    await update.effective_message.reply_text(text, reply_markup=MENU)


@authorized
async def cmd_start(update, context):
    await update.effective_message.reply_text(texts.HELP, reply_markup=MENU)


def section_command(section):
    @authorized
    async def handler(update, context):
        await reply(update, section)
    return handler


@authorized
async def cmd_mute(update, context):
    try:
        minutes = int(context.args[0]) if context.args else 60
    except ValueError:
        await update.effective_message.reply_text("İstifadə: /mute 30")
        return
    minutes = max(1, min(minutes, 1440))
    ALERTS.mute(minutes, time.time())
    await update.effective_message.reply_text(f"🔕 Xəbərdarlıqlar {minutes} dəqiqəlik susduruldu.")


@authorized
async def cmd_unmute(update, context):
    ALERTS.unmute()
    await update.effective_message.reply_text("🔔 Xəbərdarlıqlar yenidən aktivdir.")


@authorized
async def on_button(update, context):
    query = update.callback_query
    await query.answer()
    try:
        text = await build(query.data)
    except Exception:
        log.exception("Düymə xətası: %s", query.data)
        text = "❗ Məlumatı toplamaq alınmadı."
    try:
        await query.edit_message_text(text, reply_markup=MENU)
    except BadRequest as e:
        if "not modified" not in str(e).lower():
            raise


@authorized
async def on_other(update, context):
    await update.effective_message.reply_text("Bu əmri tanımadım. Menyudan seçin:", reply_markup=MENU)


async def check_job(context):
    beat()
    now = time.time()
    try:
        cpu = await asyncio.to_thread(metrics.cpu_percent)
        values = [("cpu", cpu, CFG.cpu_threshold), ("ram", metrics.ram()["percent"], CFG.ram_threshold)]
        for d in metrics.disks(CFG.disk_paths, CFG.host_root):
            values.append((f"disk:{d['path']}", d["percent"], CFG.disk_threshold))
    except Exception:
        log.exception("Yoxlama zamanı xəta")
        return
    for key, value, threshold in values:
        kind = ALERTS.evaluate(key, value, threshold, now)
        if kind is None:
            continue
        log.info("%s: %s %.1f%%", kind, key, value)
        if ALERTS.is_muted(now):
            continue
        await send_all(context.bot, texts.alert(kind, key, value, threshold, CFG.server_name))


async def daily_job(context):
    try:
        text = await build("status")
    except Exception:
        log.exception("Gündəlik hesabat alınmadı")
        return
    await send_all(context.bot, "☀️ <b>Gündəlik hesabat</b>\n\n" + text)


async def on_error(update, context):
    log.error("Xəta baş verdi", exc_info=context.error)


async def post_init(app):
    beat()
    await app.bot.set_my_commands([
        BotCommand("status", "Serverin vəziyyəti"),
        BotCommand("disk", "Disklər"),
        BotCommand("top", "Ən ağır proseslər"),
        BotCommand("net", "Şəbəkə və swap"),
        BotCommand("alerts", "Xəbərdarlıq ayarları"),
        BotCommand("mute", "Xəbərdarlıqları susdur"),
        BotCommand("unmute", "Xəbərdarlıqları aç"),
        BotCommand("menu", "Düyməli menyu"),
    ])
    await send_all(app.bot, f"🟢 <b>{escape(CFG.server_name)}</b>: bot işə düşdü.")


def main():
    app = (
        Application.builder()
        .token(CFG.token)
        .defaults(Defaults(parse_mode=ParseMode.HTML, tzinfo=TZ))
        .post_init(post_init)
        .build()
    )
    app.add_handler(CommandHandler(["start", "help", "menu"], cmd_start))
    for name in ("status", "disk", "top", "net", "alerts"):
        app.add_handler(CommandHandler(name, section_command(name)))
    app.add_handler(CommandHandler("mute", cmd_mute))
    app.add_handler(CommandHandler("unmute", cmd_unmute))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.ALL, on_other))
    app.add_error_handler(on_error)

    hour, minute = map(int, CFG.daily_report_time.split(":"))
    app.job_queue.run_repeating(check_job, interval=CFG.check_interval, first=10)
    app.job_queue.run_daily(daily_job, time=datetime.time(hour, minute, tzinfo=TZ))

    log.info("Bot başladı: %s", CFG.server_name)
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
