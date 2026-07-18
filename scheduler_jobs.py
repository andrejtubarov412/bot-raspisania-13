
# -*- coding: utf-8 -*-

import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime
from telegram_bot import send_daily_reminders, send_pending_notifications
from config import REMINDER_TIME_HOUR, REMINDER_TIME_MINUTE

logger = logging.getLogger(__name__)

def start_scheduler():
    """Запускает фоновый планировщик для ежедневных задач."""
    scheduler = BackgroundScheduler()
    # Ежедневное напоминание о завтрашней смене
    scheduler.add_job(
        send_daily_reminders,
        trigger=CronTrigger(hour=REMINDER_TIME_HOUR, minute=REMINDER_TIME_MINUTE),
        id='daily_reminder',
        replace_existing=True
    )
    # Каждые 10 минут проверяем отложенные уведомления о пожеланиях
    scheduler.add_job(
        send_pending_notifications,
        trigger=CronTrigger(minute='*/10'),
        id='pending_notifications',
        replace_existing=True
    )
    scheduler.start()
    logger.info("Планировщик запущен")
