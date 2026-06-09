"""
bot/telegram_bot.py — Telegram бот с кнопочным интерфейсом
"""

import logging
import logging.handlers
import os
import asyncio
import secrets
from datetime import datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    ContextTypes, MessageHandler, ConversationHandler, filters
)

from config import TELEGRAM_TOKEN, ADMIN_CHAT_ID, AUTO_REPORT_TIME, FEEDBACK_DAY, FEEDBACK_TIME
from core import db, mechanics, messages, feedback
from core.i18n import t

log = logging.getLogger(__name__)

# Состояния ConversationHandler
CHOOSING_LANG = 0
CONFIRMING = 1
WAITING_PIN = 2


# =============================================================================
#  ГЛАВНОЕ МЕНЮ
# =============================================================================


def lang_keyboard():
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("🇷🇺 Русский",    callback_data="lang_ru"),
        InlineKeyboardButton("🇵🇱 Polski",     callback_data="lang_pl"),
        InlineKeyboardButton("🇺🇦 Українська", callback_data="lang_uk"),
    ]])

def mechanic_keyboard(lang="ru"):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(t(lang, "btn_report"), callback_data="m_report")],
    ])


def admin_keyboard(lang="ru"):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(t(lang, "btn_report_all"), callback_data="a_reportall")],
        [InlineKeyboardButton(t(lang, "btn_mechanics"),  callback_data="a_list")],
        [InlineKeyboardButton(t(lang, "btn_add"),        callback_data="a_add")],
        [InlineKeyboardButton(t(lang, "btn_rereg"),      callback_data="a_rereg")],
        [InlineKeyboardButton(t(lang, "btn_plans"),      callback_data="a_plans")],
        [InlineKeyboardButton(t(lang, "btn_testdb"),     callback_data="a_testdb")],
    ])


def feedback_keyboard():
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("1 😞", callback_data="fb_1"),
        InlineKeyboardButton("2 😐", callback_data="fb_2"),
        InlineKeyboardButton("3 🙂", callback_data="fb_3"),
        InlineKeyboardButton("4 😊", callback_data="fb_4"),
        InlineKeyboardButton("5 🔥", callback_data="fb_5"),
    ]])


def back_keyboard(target="mechanic", lang="ru"):
    return InlineKeyboardMarkup([[
        InlineKeyboardButton(t(lang, "btn_back"), callback_data=f"back_{target}")
    ]])


# =============================================================================
#  /start — точка входа
# =============================================================================

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id

    # Администратор
    if mechanics.is_admin(chat_id):
        lang = mechanics.get_admin_lang(chat_id)
        if not lang:
            await update.message.reply_text(
                t("ru", "choose_language"),
                reply_markup=lang_keyboard()
            )
            return
        await update.message.reply_text(
            t(lang, "welcome_admin"),
            parse_mode="Markdown",
            reply_markup=admin_keyboard(lang)
        )
        return

    # Уже зарегистрированный механик
    mechanic = mechanics.get_mechanic(chat_id)
    if mechanic:
        lang = mechanic.get("lang", "ru")
        await update.message.reply_text(
            t(lang, "welcome_mechanic", name=mechanic["name"]),
            parse_mode="Markdown",
            reply_markup=mechanic_keyboard(lang)
        )
        return

    # Новый пользователь — сначала выбор языка
    await update.message.reply_text(
        t("ru", "choose_language"),
        reply_markup=lang_keyboard()
    )



async def handle_lang_select(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Пользователь выбрал язык."""
    query = update.callback_query
    await query.answer()
    chat_id = query.from_user.id
    lang = query.data.split("_")[1]  # lang_ru -> ru

    if mechanics.is_admin(chat_id):
        mechanics.set_admin_lang(chat_id, lang)
        await query.edit_message_text(
            t(lang, "welcome_admin"),
            parse_mode="Markdown",
            reply_markup=admin_keyboard(lang)
        )
        return

    mechanics.set_lang(chat_id, lang)
    await query.edit_message_text(
        t(lang, "choose_yourself"),
        reply_markup=await _build_mechanic_list(chat_id)
    )


async def _build_mechanic_list(chat_id):
    """Строит клавиатуру со списком незарегистрированных механиков."""
    try:
        conn = db.get_connection()
        mechanic_list = db.get_all_mechanics_from_db(conn)
        conn.close()
    except Exception:
        return None
    registered_ids = {m["mechanic_db_id"] for m in mechanics.get_all_mechanics()}
    available = [m for m in mechanic_list if m["id"] not in registered_ids]
    if not available:
        return None
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"👤 {m['name']}", callback_data=f"select_{m['id']}")]
        for m in available
    ])

async def show_mechanic_selector(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Показывает только ещё не привязанных механиков."""
    chat_id = update.effective_chat.id
    lang = mechanics.get_lang(chat_id) or "ru"
    try:
        conn = db.get_connection()
        mechanic_list = db.get_all_mechanics_from_db(conn)
        conn.close()
    except Exception as e:
        log.error(f"show_mechanic_selector: {e}")
        await update.message.reply_text(t(lang, "load_error"))
        return
    registered_ids = {m["mechanic_db_id"] for m in mechanics.get_all_mechanics()}
    available = [m for m in mechanic_list if m["id"] not in registered_ids]
    if not available:
        await update.message.reply_text(t(lang, "all_connected"))
        return
    buttons = [
        [InlineKeyboardButton(f"👤 {m['name']}", callback_data=f"select_{m['id']}")]
        for m in available
    ]
    await update.message.reply_text(
        t(lang, "choose_yourself"),
        reply_markup=InlineKeyboardMarkup(buttons)
    )


async def handle_select_mechanic(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Механик выбрал себя — показываем подтверждение перед вводом PIN."""
    query = update.callback_query
    await query.answer()
    chat_id = query.from_user.id
    lang = mechanics.get_lang(chat_id) or "ru"

    mechanic_db_id = int(query.data.split("_")[1])

    try:
        conn = db.get_connection()
        mechanic_list = db.get_all_mechanics_from_db(conn)
        conn.close()
        name = next((m["name"] for m in mechanic_list if m["id"] == mechanic_db_id), "?")
    except Exception as e:
        log.warning(f"Не удалось получить имя для db_id={mechanic_db_id}: {e}")
        name = f"ID {mechanic_db_id}"

    ctx.user_data["pending_mechanic_id"]   = mechanic_db_id
    ctx.user_data["pending_mechanic_name"] = name
    ctx.user_data["pending_lang"]          = lang

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton(t(lang, "yes_its_me"),  callback_data=f"confirm_{mechanic_db_id}")],
        [InlineKeyboardButton(t(lang, "no_reselect"), callback_data="reselect")],
    ])
    await query.edit_message_text(
        t(lang, "confirm_question", name=name),
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    return CONFIRMING


async def handle_confirm_mechanic(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Механик подтвердил выбор — теперь просим PIN."""
    query = update.callback_query
    await query.answer()
    name = ctx.user_data.get("pending_mechanic_name", "?")
    lang = ctx.user_data.get("pending_lang", "ru")
    await query.edit_message_text(
        t(lang, "enter_pin", name=name),
        parse_mode="Markdown"
    )
    return WAITING_PIN


async def handle_reselect(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Механик нажал 'Нет' — возвращаем список."""
    query = update.callback_query
    await query.answer()
    lang = ctx.user_data.get("pending_lang", "ru")
    ctx.user_data.clear()
    ctx.user_data["pending_lang"] = lang  # сохраняем язык после clear

    try:
        conn = db.get_connection()
        mechanic_list = db.get_all_mechanics_from_db(conn)
        conn.close()
    except Exception as e:
        log.error(f"handle_reselect: {e}")
        await query.edit_message_text(t(lang, "load_error"))
        return ConversationHandler.END

    registered_ids = {m["mechanic_db_id"] for m in mechanics.get_all_mechanics()}
    available = [m for m in mechanic_list if m["id"] not in registered_ids]

    if not available:
        await query.edit_message_text(t(lang, "all_connected"))
        return ConversationHandler.END

    buttons = [
        [InlineKeyboardButton(f"👤 {m['name']}", callback_data=f"select_{m['id']}")]
        for m in available
    ]
    await query.edit_message_text(
        t(lang, "choose_yourself"),
        reply_markup=InlineKeyboardMarkup(buttons)
    )


async def handle_pin_input(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Проверяем PIN и регистрируем механика."""
    chat_id = update.effective_chat.id
    entered_pin = update.message.text.strip()
    mechanic_db_id = ctx.user_data.get("pending_mechanic_id")
    mechanic_name  = ctx.user_data.get("pending_mechanic_name")
    lang           = ctx.user_data.get("pending_lang", "ru")

    if not mechanic_db_id:
        await update.message.reply_text(t(lang, "not_registered"))
        return ConversationHandler.END

    can_try, attempts_left = mechanics.check_pin_attempts(mechanic_db_id)
    if not can_try:
        log.warning(f"PIN заблокирован для db_id={mechanic_db_id}, chat_id={chat_id}")
        await update.message.reply_text(t(lang, "pin_blocked"))
        return ConversationHandler.END

    correct_pin = mechanics.get_pin(mechanic_db_id)
    if not correct_pin:
        await update.message.reply_text(t(lang, "pin_not_set"))
        return ConversationHandler.END

    if entered_pin != correct_pin:
        mechanics.record_pin_fail(mechanic_db_id)
        _, left = mechanics.check_pin_attempts(mechanic_db_id)
        if left > 0:
            await update.message.reply_text(t(lang, "pin_wrong", left=left))
            return WAITING_PIN
        else:
            await update.message.reply_text(t(lang, "pin_blocked"))
            return ConversationHandler.END

    lang = mechanics.get_lang(chat_id) or lang
    mechanics.fix_double_registration(chat_id, mechanic_db_id)
    mechanics.register_mechanic(chat_id, mechanic_db_id, mechanic_name)
    mechanics.set_lang(chat_id, lang)

    await update.message.reply_text(
        t(lang, "connected", name=mechanic_name),
        parse_mode="Markdown",
        reply_markup=mechanic_keyboard(lang)
    )

    try:
        admin_lang = mechanics.get_admin_lang(ADMIN_CHAT_ID) or "ru"
        await ctx.bot.send_message(
            chat_id=ADMIN_CHAT_ID,
            text=t(admin_lang, "mechanic_joined", name=mechanic_name),
            parse_mode="Markdown"
        )
    except Exception as e:
        log.warning(f"Не удалось уведомить администратора: {e}")

    ctx.user_data.clear()
    return ConversationHandler.END


async def handle_pin_cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    lang = ctx.user_data.get("pending_lang", "ru")
    ctx.user_data.clear()
    await update.message.reply_text(t(lang, "cancelled"))
    return ConversationHandler.END


async def handle_mechanic_buttons(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    chat_id = query.from_user.id

    mechanic = mechanics.get_mechanic(chat_id)
    if not mechanic:
        await query.edit_message_text(messages.not_registered())
        return

    data = query.data

    if data == "m_report":
        try:
            conn = db.get_connection()
            today = db.get_mechanic_stats_today(conn, mechanic["mechanic_db_id"])
            month = db.get_mechanic_stats_month(conn, mechanic["mechanic_db_id"])
            conn.close()
            plan = mechanic.get("monthly_plan", 12000)
            lang = mechanic.get("lang", "ru")
            text = messages.report_combined(mechanic["name"], today, month, plan, lang)
        except Exception as e:
            log.error(f"m_report: {e}")
            text = messages.error_db()
        await query.edit_message_text(
            text, parse_mode="Markdown",
            reply_markup=back_keyboard("mechanic")
        )

    elif data == "back_mechanic":
        lang = mechanic.get("lang", "ru")
        await query.edit_message_text(
            t(lang, "welcome_mechanic", name=mechanic["name"]),
            parse_mode="Markdown",
            reply_markup=mechanic_keyboard(lang)
        )


# =============================================================================
#  КНОПКИ АДМИНИСТРАТОРА
# =============================================================================

async def handle_admin_buttons(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    chat_id = query.from_user.id

    if not mechanics.is_admin(chat_id):
        await query.edit_message_text(t(lang, "no_access"))
        return

    lang = mechanics.get_admin_lang(chat_id) or "ru"
    data = query.data

    if data == "a_reportall":
        all_m = mechanics.get_all_mechanics()
        if not all_m:
            await query.edit_message_text(
                t(lang, "no_mechanics"),
                reply_markup=back_keyboard("admin", lang)
            )
            return
        try:
            import calendar
            from datetime import date as _date
            conn = db.get_connection()
            today_str = datetime.now().strftime("%d.%m.%Y")
            now = datetime.now()
            _, days_in_month = calendar.monthrange(now.year, now.month)
            work_days = sum(1 for d in range(1, days_in_month+1)
                            if _date(now.year, now.month, d).weekday() < 5)
            lines_out = [f"📊 *{today_str}*\n"]
            total_today, total_month, total_plan = 0, 0, 0
            for m in all_m:
                s_today = db.get_mechanic_stats_today(conn, m["mechanic_db_id"])
                s_month = db.get_mechanic_stats_month(conn, m["mechanic_db_id"])
                plan = m.get("monthly_plan", 12000)
                day_plan = round(plan / work_days) if work_days > 0 else 0
                today_amt = s_today["amount"]
                month_amt = s_month["amount"]
                diff = today_amt - day_plan
                day_status = f"✅ +{diff:,.0f}" if diff >= 0 else f"⚠️ {diff:,.0f}"
                percent = min(100, int(month_amt / plan * 100)) if plan > 0 else 0
                bar = chr(9619)*(percent//10) + chr(9617)*(10-percent//10)
                total_today += today_amt
                total_month += month_amt
                total_plan  += plan
                lines_out.append(
                    f"👤 *{m['name']}*\n"
                    f"   Сегодня: *{today_amt:,.0f}* / {day_plan:,.0f} PLN {day_status}\n"
                    f"   Месяц: *{month_amt:,.0f}* / {plan:,.0f} PLN [{bar}] {percent}%"
                )
            conn.close()
            lines_out.append(
                f"\n📌 *{total_today:,.0f} PLN*\n"
                f"📌 *{total_month:,.0f} / {total_plan:,.0f} PLN*"
            )
            text = "\n\n".join(lines_out)
        except Exception as e:
            log.error(f"a_reportall: {e}")
            text = messages.error_db()
        await query.edit_message_text(
            text, parse_mode="Markdown",
            reply_markup=back_keyboard("admin", lang)
        )

    elif data == "a_list":
        all_m = mechanics.get_all_mechanics()
        if not all_m:
            text = t(lang, "no_mechanics")
        else:
            lines = [t(lang, "mechanics_list")]
            for i, m in enumerate(all_m, 1):
                plan = m.get("monthly_plan", "?")
                lines.append(f"{i}. *{m['name']}* — {t(lang, 'plan_label')} {plan} PLN")
            text = "\n".join(lines)
        await query.edit_message_text(
            text, parse_mode="Markdown",
            reply_markup=back_keyboard("admin", lang)
        )

    elif data == "a_add":
        # Показываем механиков из базы которых ещё нет в боте
        try:
            conn = db.get_connection()
            all_in_db = db.get_all_mechanics_from_db(conn)
            conn.close()
        except Exception as e:
            log.error(f"a_add: ошибка чтения списка механиков из базы: {e}")
            await query.edit_message_text(
                t(lang, "error_db"),
                reply_markup=back_keyboard("admin", lang)
            )
            return

        registered_ids = {m["mechanic_db_id"] for m in mechanics.get_all_mechanics()}
        unregistered = [m for m in all_in_db if m["id"] not in registered_ids]

        if not unregistered:
            await query.edit_message_text(
                t(lang, "all_added"),
                reply_markup=back_keyboard("admin", lang)
            )
            return

        buttons = [
            [InlineKeyboardButton(f"➕ {m['name']}", callback_data=f"a_setpin_{m['id']}_{m['name']}")]
            for m in unregistered
        ]
        buttons.append([InlineKeyboardButton(t(lang, "btn_back"), callback_data="back_admin")])
        await query.edit_message_text(
            t(lang, "choose_mechanic_pin"),
            reply_markup=InlineKeyboardMarkup(buttons)
        )

    elif data.startswith("a_setpin_"):
        # Генерируем PIN и сохраняем
        parts = data.split("_", 3)
        mechanic_db_id = int(parts[2])
        mechanic_name  = parts[3]
        pin = mechanics.create_pin(mechanic_db_id)
        await query.edit_message_text(
            t(lang, "pin_created", name=mechanic_name, pin=pin),
            parse_mode="Markdown",
            reply_markup=back_keyboard("admin", lang)
        )

    elif data == "a_feedback":
        summary = feedback.get_feedback_summary()
        if not summary:
            text = t(lang, "no_mechanics")
        else:
            lines = ["💬 *Средняя мотивация:*\n"]
            for r in summary:
                bar = "⭐" * round(r["avg"])
                lines.append(f"👤 *{r['name']}*: {r['avg']}/5 {bar}")
            text = "\n".join(lines)
        await query.edit_message_text(
            text, parse_mode="Markdown",
            reply_markup=back_keyboard("admin", lang)
        )

    elif data == "a_testdb":
        ok = db.test_connection()
        text = (
            t(lang, "db_ok")
            if ok else
            t(lang, "db_error")
        )
        await query.edit_message_text(
            text, parse_mode="Markdown",
            reply_markup=back_keyboard("admin", lang)
        )

    elif data == "a_rereg":
        # Показываем список зарегистрированных механиков для сброса
        all_m = mechanics.get_all_mechanics()
        if not all_m:
            await query.edit_message_text(
                t(lang, "no_mechanics"),
                reply_markup=back_keyboard("admin", lang)
            )
            return
        buttons = [
            [InlineKeyboardButton(f"🔄 {m['name']}", callback_data=f"a_resetreg_{m['mechanic_db_id']}_{m['name']}")]
            for m in all_m
        ]
        buttons.append([InlineKeyboardButton(t(lang, "btn_back"), callback_data="back_admin")])
        await query.edit_message_text(
            t(lang, "choose_rereg"),
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(buttons)
        )

    elif data.startswith("a_resetreg_"):
        # Сбрасываем привязку и выдаём новый PIN
        parts = data.split("_", 3)
        mechanic_db_id = int(parts[2])
        mechanic_name  = parts[3]

        # Удаляем текущую привязку
        mechanics.unregister_mechanic(mechanic_db_id)
        # Создаём новый PIN
        new_pin = mechanics.create_pin(mechanic_db_id)
        log.info(f"Перерегистрация: {mechanic_name} (db_id={mechanic_db_id}), новый PIN")

        await query.edit_message_text(
            t(lang, "rereg_done", name=mechanic_name, pin=new_pin),
            parse_mode="Markdown",
            reply_markup=back_keyboard("admin", lang)
        )

    elif data.startswith("a_setplan_"):
        parts = data.split("_", 3)
        mechanic_db_id = int(parts[2])
        mechanic_name  = parts[3]
        ctx.user_data["setplan_id"]   = mechanic_db_id
        ctx.user_data["setplan_name"] = mechanic_name
        ctx.user_data["setplan_lang"] = lang
        await query.edit_message_text(
            t(lang, "enter_plan", name=mechanic_name),
            parse_mode="Markdown"
        )

    elif data == "a_plans":
        all_m = mechanics.get_all_mechanics()
        if not all_m:
            await query.edit_message_text(t(lang, "no_mechanics"), reply_markup=back_keyboard("admin", lang))
            return
        lines = [t(lang, "plans_title")]
        buttons = []
        for m in all_m:
            plan = m.get("monthly_plan", 12000)
            lines.append(f"👤 *{m['name']}* — {plan:,} PLN")
            buttons.append([InlineKeyboardButton(
                f"✏️ {m['name']}", callback_data=f"a_setplan_{m['mechanic_db_id']}_{m['name']}"
            )])
        buttons.append([InlineKeyboardButton(t(lang, "btn_back"), callback_data="back_admin")])
        await query.edit_message_text(
            "\n".join(lines),
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(buttons)
        )

    elif data.startswith("a_setplan_"):
        parts = data.split("_", 3)
        mechanic_db_id = int(parts[2])
        mechanic_name  = parts[3]
        ctx.user_data["setplan_id"]   = mechanic_db_id
        ctx.user_data["setplan_name"] = mechanic_name
        ctx.user_data["setplan_lang"] = lang
        await query.edit_message_text(
            t(lang, "enter_plan", name=mechanic_name),
            parse_mode="Markdown"
        )

    elif data == "back_admin":
        lang = mechanics.get_admin_lang(chat_id)
        await query.edit_message_text(
            t(lang, "admin_panel"),
            reply_markup=admin_keyboard(lang)
        )


# =============================================================================
#  КНОПКИ МОТИВАЦИИ
# =============================================================================

async def handle_feedback_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    chat_id = query.from_user.id
    mechanic = mechanics.get_mechanic(chat_id)
    if not mechanic:
        return

    score = int(query.data.split("_")[1])
    feedback.save_feedback(chat_id, mechanic["name"], mechanic["mechanic_db_id"], score)

    emojis = {1: "😞", 2: "😐", 3: "🙂", 4: "😊", 5: "🔥"}
    await query.edit_message_text(
        f"Спасибо! Оценка *{score}/5* {emojis[score]} сохранена.",
        parse_mode="Markdown",
        reply_markup=back_keyboard("mechanic")
    )


async def cmd_myid(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"Твой Telegram ID: `{update.effective_chat.id}`",
        parse_mode="Markdown"
    )


# =============================================================================
#  ПЛАНИРОВЩИК
# =============================================================================

async def scheduled_daily_report(app):
    log.info("Автоотчёт...")
    all_m = mechanics.get_all_mechanics()
    if not all_m:
        return
    try:
        conn = db.get_connection()
        for m in all_m:
            try:
                stats = db.get_mechanic_stats_today(conn, m["mechanic_db_id"])
                text = messages.report_today(m["name"], stats)
                await app.bot.send_message(
                    chat_id=m["chat_id"], text=text,
                    parse_mode="Markdown",
                    reply_markup=mechanic_keyboard()
                )
                feedback.save_daily_snapshot(
                    m["chat_id"], m["name"], m["mechanic_db_id"],
                    stats["date"], stats["hours"], stats["amount"]
                )
            except Exception as e:
                log.error(f"Автоотчёт {m['name']}: {e}")
        conn.close()
    except Exception as e:
        log.error(f"scheduled_daily_report: {e}")


async def scheduled_feedback_request(app):
    log.info("Запрос мотивации...")
    for m in mechanics.get_all_mechanics():
        try:
            await app.bot.send_message(
                chat_id=m["chat_id"],
                text=messages.feedback_question(),
                parse_mode="Markdown",
                reply_markup=feedback_keyboard()
            )
        except Exception as e:
            log.error(f"Мотивация {m['name']}: {e}")



async def handle_plan_input(update, ctx):
    chat_id = update.effective_chat.id
    if not mechanics.is_admin(chat_id):
        return
    mechanic_db_id = ctx.user_data.get("setplan_id")
    mechanic_name  = ctx.user_data.get("setplan_name")
    lang           = ctx.user_data.get("setplan_lang", "ru")
    if not mechanic_db_id:
        return
    try:
        new_plan = int(update.message.text.strip().replace(" ", "").replace(",", ""))
        if new_plan <= 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text(t(lang, "plan_invalid"))
        return
    mechanics.set_mechanic_plan(mechanic_db_id, new_plan)
    ctx.user_data.pop("setplan_id", None)
    ctx.user_data.pop("setplan_name", None)
    ctx.user_data.pop("setplan_lang", None)
    log.info(f"План для '{mechanic_name}': {new_plan} PLN")
    await update.message.reply_text(
        t(lang, "plan_updated", name=mechanic_name, plan=new_plan),
        parse_mode="Markdown",
        reply_markup=admin_keyboard(lang)
    )

async def setup_scheduler(app):
    """Планировщик на встроенном JobQueue из python-telegram-bot (без aiocron)."""
    from datetime import time as dtime

    rh, rm = map(int, AUTO_REPORT_TIME.split(":"))
    fh, fm = map(int, FEEDBACK_TIME.split(":"))

    day_map = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
               "friday": 4, "saturday": 5, "sunday": 6}
    fdow = day_map.get(FEEDBACK_DAY.lower(), 4)

    # Ежедневный отчёт
    app.job_queue.run_daily(
        lambda ctx: asyncio.ensure_future(scheduled_daily_report(app)),
        time=dtime(hour=rh, minute=rm),
        name="daily_report"
    )

    # Еженедельный запрос мотивации
    app.job_queue.run_daily(
        lambda ctx: asyncio.ensure_future(scheduled_feedback_request(app)),
        time=dtime(hour=fh, minute=fm),
        days=(fdow,),
        name="weekly_feedback"
    )

    log.info(f"Планировщик: отчёт в {AUTO_REPORT_TIME}, мотивация {FEEDBACK_DAY} в {FEEDBACK_TIME}")


# =============================================================================
#  ЗАПУСК
# =============================================================================

def run():
    os.makedirs("logs", exist_ok=True)
    os.makedirs("data", exist_ok=True)

    logging.basicConfig(
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        level=logging.INFO,
        handlers=[
            logging.handlers.RotatingFileHandler(
                "logs/bot.log", encoding="utf-8",
                maxBytes=2*1024*1024,  # 2 MB максимум
                backupCount=3          # хранить 3 архива
            ),
            logging.StreamHandler()
        ]
    )

    # Убираем спам от httpx (getUpdates каждые 10 сек)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("apscheduler").setLevel(logging.WARNING)

    log.info("Проверка подключения к базе...")
    if not db.test_connection():
        log.warning("⚠️  Нет подключения к базе. Проверь config.py!")

    app = Application.builder().token(TELEGRAM_TOKEN).post_init(setup_scheduler).build()

    # ConversationHandler: выбор → подтверждение → PIN
    conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(handle_select_mechanic, pattern="^select_"),
        ],
        states={
            CONFIRMING: [
                CallbackQueryHandler(handle_confirm_mechanic, pattern="^confirm_"),
                CallbackQueryHandler(handle_reselect,         pattern="^reselect$"),
            ],
            WAITING_PIN: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_pin_input),
            ],
        },
        fallbacks=[CommandHandler("start", handle_pin_cancel)],
        per_message=False,
    )

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("myid",  cmd_myid))
    app.add_handler(CallbackQueryHandler(handle_lang_select, pattern="^lang_"))
    app.add_handler(conv)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_plan_input))
    app.add_handler(CallbackQueryHandler(handle_mechanic_buttons, pattern="^m_|^back_mechanic"))
    app.add_handler(CallbackQueryHandler(handle_admin_buttons,    pattern="^a_|^back_admin"))
    app.add_handler(CallbackQueryHandler(handle_feedback_callback, pattern="^fb_"))

    log.info("🤖 Бот запущен!")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    run()
