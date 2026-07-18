# -*- coding: utf-8 -*-

import logging
import threading
import time
from datetime import datetime, timedelta
from telegram import Update, Bot
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters
from config import TELEGRAM_BOT_TOKEN
from database import Database

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

db = Database()
bot = Bot(token=TELEGRAM_BOT_TOKEN)

# ---------- Команды бота ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Привет! Я бот для системы расписания.\n\n"
        "📌 Чтобы привязать аккаунт, отправь команду:\n"
        "/bind логин пароль\n"
        "Например: /bind admin admin123\n\n"
        "📌 Другие команды:\n"
        "/my_schedule — получить расписание на текущую неделю\n"
        "/my_hours — получить часы за прошлую неделю\n"
        "/unbind — отвязать аккаунт"
    )

async def bind(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if len(args) < 2:
        await update.message.reply_text("❌ Используй: /bind логин пароль")
        return
    username, password = args[0], ' '.join(args[1:])
    user = db.authenticate(username, password)
    if not user:
        await update.message.reply_text("❌ Неверный логин или пароль")
        return
    existing = db.get_telegram_id(user['id'])
    if existing and existing != update.effective_user.id:
        await update.message.reply_text("❌ Этот аккаунт уже привязан к другому Telegram.")
        return
    db.set_telegram_id(user['id'], update.effective_user.id)
    await update.message.reply_text(f"✅ Аккаунт {user['full_name']} привязан! Теперь вы будете получать уведомления.")

async def unbind(update: Update, context: ContextTypes.DEFAULT_TYPE):
    account = db.get_account_by_telegram_id(update.effective_user.id)
    if not account:
        await update.message.reply_text("❌ Ваш аккаунт не привязан.")
        return
    db.remove_telegram_id(account['id'])
    await update.message.reply_text("✅ Аккаунт отвязан.")

async def my_schedule(update: Update, context: ContextTypes.DEFAULT_TYPE):
    account = db.get_account_by_telegram_id(update.effective_user.id)
    if not account:
        await update.message.reply_text("❌ Вы не привязаны. Используйте /bind")
        return
    week_start = db.get_schedule_week_start()
    if not week_start:
        await update.message.reply_text("❌ Расписание ещё не сгенерировано.")
        return
    schedule = db.get_schedule()
    user_schedule = {}
    for day, shift, acc_id, full_name in schedule:
        if acc_id == account['id']:
            user_schedule[day] = shift
    if not user_schedule:
        await update.message.reply_text("У вас нет смен на эту неделю.")
        return
    text = f"📅 Ваше расписание на неделю {week_start}:\n"
    for day in ['понедельник','вторник','среда','четверг','пятница','суббота','воскресенье']:
        shift = user_schedule.get(day, '—')
        text += f"{day}: {shift}\n"
    await update.message.reply_text(text)

async def my_hours(update: Update, context: ContextTypes.DEFAULT_TYPE):
    account = db.get_account_by_telegram_id(update.effective_user.id)
    if not account:
        await update.message.reply_text("❌ Вы не привязаны. Используйте /bind")
        return
    today = datetime.now().date()
    monday = today - timedelta(days=today.weekday())
    start = monday - timedelta(days=7)
    end = monday - timedelta(days=1)
    hours = db.get_hours_for_user_week(account['id'], start.strftime('%Y-%m-%d'), end.strftime('%Y-%m-%d'))
    if not hours:
        await update.message.reply_text("Нет часов за прошлую неделю.")
        return
    text = f"⏱ Ваши часы за прошлую неделю ({start} – {end}):\n"
    total = 0
    for date, h, shift in hours:
        text += f"{date}: {h}ч ({shift})\n"
        total += h
    text += f"\nИтого: {total}ч"
    await update.message.reply_text(text)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Используйте команды /start, /bind, /my_schedule, /my_hours, /unbind")

# ---------- Функции для отправки уведомлений ----------
def send_notification(telegram_id, text):
    try:
        bot.send_message(chat_id=telegram_id, text=text)
    except Exception as e:
        logger.error(f"Ошибка отправки {telegram_id}: {e}")

def send_schedule_notifications(week_start):
    users = db.get_all_telegram_users()
    schedule = db.get_schedule()
    for account_id, full_name, telegram_id in users:
        user_schedule = {}
        for day, shift, acc_id, fname in schedule:
            if acc_id == account_id:
                user_schedule[day] = shift
        if not user_schedule:
            continue
        text = f"📅 Новое расписание на неделю {week_start}:\n"
        for day in ['понедельник','вторник','среда','четверг','пятница','суббота','воскресенье']:
            shift = user_schedule.get(day, '—')
            text += f"{day}: {shift}\n"
        send_notification(telegram_id, text)
        logger.info(f"Уведомление отправлено {full_name}")

def send_daily_reminder():
    today = datetime.now().date()
    tomorrow = today + timedelta(days=1)
    days_map = {0: 'понедельник', 1: 'вторник', 2: 'среда', 3: 'четверг',
                4: 'пятница', 5: 'суббота', 6: 'воскресенье'}
    day_name = days_map[tomorrow.weekday()]
    schedule = db.get_schedule()
    for day, shift, account_id, full_name in schedule:
        if day == day_name:
            telegram_id = db.get_telegram_id(account_id)
            if telegram_id:
                text = f"🔔 Напоминание: завтра ({tomorrow.strftime('%d.%m')}) у вас смена {shift}."
                send_notification(telegram_id, text)
                logger.info(f"Напоминание отправлено {full_name}")

def send_wish_reminder():
    users = db.get_all_telegram_users()
    for account_id, full_name, telegram_id in users:
        text = "📝 Напоминание: не забудьте оставить пожелания по сменам на следующую неделю! Сделайте это в веб-интерфейсе."
        send_notification(telegram_id, text)
    logger.info("Напоминание о пожеланиях отправлено")

# ---------- Планировщик ----------
def scheduler_loop():
    days_map = {0: 'понедельник', 1: 'вторник', 2: 'среда', 3: 'четверг',
                4: 'пятница', 5: 'суббота', 6: 'воскресенье'}
    while True:
        try:
            now = datetime.now()
            # Проверка уведомления о пожеланиях
            if db.get_setting('wish_reminder_enabled', '1') == '1':
                day_str = db.get_setting('wish_reminder_day', 'понедельник')
                time_str = db.get_setting('wish_reminder_time', '10:00')
                target_hour, target_min = map(int, time_str.split(':'))
                if now.weekday() == list(days_map.keys())[list(days_map.values()).index(day_str)]:
                    if now.hour == target_hour and now.minute == target_min:
                        send_wish_reminder()
                        time.sleep(60)  # чтобы не дублировать

            # Проверка ежедневного напоминания за день до смены
            if db.get_setting('daily_reminder_enabled', '1') == '1':
                if now.hour == 20 and now.minute == 0:
                    send_daily_reminder()
                    time.sleep(60)

            time.sleep(60)  # проверять каждую минуту
        except Exception as e:
            logger.error(f"Ошибка в планировщике: {e}")
            time.sleep(60)

# ---------- Запуск бота ----------
def run_bot():
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("bind", bind))
    app.add_handler(CommandHandler("unbind", unbind))
    app.add_handler(CommandHandler("my_schedule", my_schedule))
    app.add_handler(CommandHandler("my_hours", my_hours))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    scheduler_thread = threading.Thread(target=scheduler_loop, daemon=True)
    scheduler_thread.start()

    app.run_polling()

if __name__ == '__main__':
    run_bot()
