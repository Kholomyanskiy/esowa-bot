"""
core/messages.py — шаблоны сообщений для механиков
"""

from datetime import date


def report_today(mechanic_name: str, stats: dict) -> str:
    d = stats["date"].strftime("%d.%m.%Y")
    hours   = stats["hours"]
    amount  = stats["amount"]
    count   = stats["count"]

    # Мотивационная фраза
    if hours >= 8:
        motivation = "🔥 Отличный день! Так держать!"
    elif hours >= 5:
        motivation = "💪 Хороший темп, продолжай!"
    elif hours > 0:
        motivation = "⚡ Ещё есть время поднажать!"
    else:
        motivation = "📋 Сегодня пока нет работ."

    return (
        f"📊 *Отчёт за сегодня* ({d})\n"
        f"👨‍🔧 {mechanic_name}\n"
        f"━━━━━━━━━━━━━━\n"
        f"🔧 Выполнено работ: *{count}*\n"
        f"⏱ Часы: *{hours:.1f} ч*\n"
        f"💰 Сумма: *{amount:,.0f} PLN*\n"
        f"━━━━━━━━━━━━━━\n"
        f"{motivation}"
    )


def report_month(mechanic_name: str, stats: dict, monthly_plan: float) -> str:
    start = stats["month_start"].strftime("%d.%m")
    today_str = stats["today"].strftime("%d.%m.%Y")
    amount  = stats["amount"]
    hours   = stats["hours"]
    count   = stats["count"]
    remain  = max(0, monthly_plan - amount)
    percent = min(100, int(amount / monthly_plan * 100)) if monthly_plan > 0 else 0

    # Прогресс-бар (10 блоков)
    filled = percent // 10
    bar = "▓" * filled + "░" * (10 - filled)

    if remain <= 0:
        finish_msg = "🏆 *План выполнен!* Молодец!"
    elif remain < monthly_plan * 0.2:
        finish_msg = f"🎯 До плана осталось: *{remain:,.0f} PLN* — почти!"
    else:
        finish_msg = f"📈 До плана осталось: *{remain:,.0f} PLN*"

    return (
        f"📅 *Отчёт за месяц* ({start} — {today_str})\n"
        f"👨‍🔧 {mechanic_name}\n"
        f"━━━━━━━━━━━━━━\n"
        f"🔧 Работ выполнено: *{count}*\n"
        f"⏱ Часов: *{hours:.1f} ч*\n"
        f"💰 Сумма: *{amount:,.0f} PLN*\n"
        f"🎯 План: *{monthly_plan:,.0f} PLN*\n"
        f"━━━━━━━━━━━━━━\n"
        f"[{bar}] {percent}%\n"
        f"{finish_msg}"
    )


def welcome_new(mechanic_name: str) -> str:
    return (
        f"✅ Привет, *{mechanic_name}*!\n\n"
        f"Ты успешно подключён к системе отчётности.\n\n"
        f"Доступные команды:\n"
        f"📊 /today — выработка за сегодня\n"
        f"📅 /month — выработка за месяц\n"
        f"💬 /feedback — оценить мотивацию\n"
        f"ℹ️ /help — помощь"
    )


def feedback_question() -> str:
    return (
        f"💬 *Как твоя мотивация сегодня?*\n\n"
        f"Оцени от 1 до 5:\n"
        f"1 — 😞 совсем не хочется\n"
        f"2 — 😐 так себе\n"
        f"3 — 🙂 нормально\n"
        f"4 — 😊 хорошо\n"
        f"5 — 🔥 заряжен на 100%!"
    )


def not_registered() -> str:
    return (
        "❌ Ты ещё не подключён к системе.\n\n"
        "Попроси руководителя прислать тебе персональную ссылку для подключения."
    )


def error_db() -> str:
    return "⚠️ Временная ошибка при получении данных. Попробуй позже или сообщи администратору."



def report_combined(mechanic_name, today, month, monthly_plan, lang="ru"):
    from core.i18n import t as _t
    d       = today["date"].strftime("%d.%m.%Y")
    t_hours = today["hours"]
    t_amt   = today["amount"]
    t_count = today["count"]
    m_start = month["month_start"].strftime("%d.%m")
    m_hours = month["hours"]
    m_amt   = month["amount"]
    m_count = month["count"]
    remain  = max(0, monthly_plan - m_amt)
    percent = min(100, int(m_amt / monthly_plan * 100)) if monthly_plan > 0 else 0
    bar     = chr(9619) * (percent // 10) + chr(9617) * (10 - percent // 10)
    h       = _t(lang, "hours")
    w       = _t(lang, "works")

    if t_hours >= 8:   day_msg = _t(lang, "day_great")
    elif t_hours >= 5: day_msg = _t(lang, "day_good")
    elif t_hours > 0:  day_msg = _t(lang, "day_push")
    else:              day_msg = _t(lang, "day_empty")

    if remain <= 0:
        plan_msg = _t(lang, "plan_done")
    elif remain < monthly_plan * 0.2:
        plan_msg = _t(lang, "plan_close", remain=remain)
    else:
        plan_msg = _t(lang, "plan_left", remain=remain)

    sep = "━━━━━━━━━━━━━━"
    result = [
        "👨‍🔧 *{}*".format(mechanic_name),
        "📅 {}".format(d),
        sep,
        "*{}*".format(_t(lang, "today")),
        "🔧 {}: *{}*  ⏱ *{:.1f} {}*  💰 *{:,.0f} PLN*".format(w, t_count, t_hours, h, t_amt),
        day_msg,
        sep,
        "*{}* ({} — {})".format(_t(lang, "month"), m_start, d),
        "🔧 {}: *{}*  ⏱ *{:.1f} {}*".format(w, m_count, m_hours, h),
        "💰 *{:,.0f}* / *{:,.0f} PLN*".format(m_amt, monthly_plan),
        "[{}] {}%".format(bar, percent),
        plan_msg,
    ]
    return "\n".join(result)
