# -*- coding: utf-8 -*-

from datetime import datetime, timedelta
from config import DAYS, SHIFT_HOURS
from database import Database

db = Database()

def format_schedule_for_user(user_id, week_start_str):
    """Формирует текст расписания для конкретного пользователя на неделю."""
    week_start = datetime.strptime(week_start_str, '%Y-%m-%d').date()
    # Получаем все смены пользователя
    db.c.execute('SELECT day, shift FROM schedule WHERE account_id = ?', (user_id,))
    rows = db.c.fetchall()
    if not rows:
        return None
    schedule_by_day = {day: shift for day, shift in rows}
    lines = []
    for i, day in enumerate(DAYS):
        date_obj = week_start + timedelta(days=i)
        date_str = date_obj.strftime('%d.%m')
        shift = schedule_by_day.get(day)
        if shift:
            hours = SHIFT_HOURS.get(shift, 0)
            lines.append(f"{day} ({date_str}): {shift} ({hours} ч)")
        else:
            lines.append(f"{day} ({date_str}): выходной")
    return "\n".join(lines)

def get_user_schedule_text(user_id, week_start_str):
    # Алиас для обратной совместимости
    return format_schedule_for_user(user_id, week_start_str)
