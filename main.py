import requests
import time
import os
import re
import json
from datetime import datetime, timedelta
from dotenv import load_dotenv
from collections import defaultdict

load_dotenv()

# ========== КОНФИГУРАЦИЯ ==========
SUPABASE_URL = 'https://adkdzogbtsgtsvdawbit.supabase.co'
SUPABASE_ANON_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImFka2R6b2didHNndHN2ZGF3Yml0Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzU3MjQ4MDIsImV4cCI6MjA5MTMwMDgwMn0.q-FmLi_xIRvQanyJn5PGGu4xe-_gkxOWDSqIgSkPrWE'

VK_TOKEN = os.getenv('VK_GROUP_TOKEN', '')
ADMIN_ID = os.getenv('ADMIN_VK_ID', '')
GROUP_ID = os.getenv('GROUP_ID', '')

# Mailo Post настройки
MAILOPOST_API_KEY = '99cc33b1d11d7aa49abc2b51a0786b22'
FROM_EMAIL = 'mihailvil15@gmail.com'
FROM_NAME = 'DanceFlow School'

last_processed_id = None

# Кэш для заявок
enrollments_cache = []
last_cache_update = 0
CACHE_TTL = 60

# Эмодзи для направлений
DIRECTION_EMOJIS = {
    "Хастл": "💃", "Кизомба": "🕺", "Бачата": "💃", "Танго": "🕺",
    "Контемп": "💃", "Сальса": "🕺", "Реггетон": "💃", "Hip-Hop": "🕺",
    "Танцы для начинающих": "🌟", "Не знаю, нужна консультация": "❓"
}

# ========== ФУНКЦИИ ДЛЯ РАБОТЫ С ДАННЫМИ ==========
def get_records(force_refresh=False):
    """Получение записей из Supabase с кэшированием"""
    global enrollments_cache, last_cache_update
    
    now = time.time()
    if not force_refresh and enrollments_cache and (now - last_cache_update) < CACHE_TTL:
        return enrollments_cache
    
    headers = {
        'apikey': SUPABASE_ANON_KEY,
        'Authorization': f'Bearer {SUPABASE_ANON_KEY}'
    }
    try:
        response = requests.get(
            f"{SUPABASE_URL}/rest/v1/course_enrollments",
            headers=headers,
            params={'select': '*', 'order': 'id.desc', 'limit': 200},
            timeout=30
        )
        if response.status_code == 200:
            enrollments_cache = response.json()
            last_cache_update = now
            return enrollments_cache
        else:
            print(f"Ошибка Supabase: {response.status_code}")
            return []
    except Exception as e:
        print(f"Ошибка: {e}")
        return []

def get_stats():
    """Получение статистики по заявкам"""
    records = get_records()
    if not records:
        return None
    
    direction_stats = defaultdict(int)
    for r in records:
        direction = r.get('direction', 'Не указано')
        if direction and direction != 'None':
            direction_stats[direction] += 1
    
    return {
        'total': len(records),
        'today': sum(1 for r in records if r.get('created_at', '').startswith(datetime.now().strftime('%Y-%m-%d'))),
        'week': sum(1 for r in records if r.get('created_at', '') > (datetime.now() - timedelta(days=7)).isoformat()),
        'month': sum(1 for r in records if r.get('created_at', '') > (datetime.now() - timedelta(days=30)).isoformat()),
        'by_direction': dict(direction_stats)
    }

def search_enrollments(query):
    """Поиск заявок по имени, email или телефону"""
    records = get_records()
    query_lower = query.lower()
    results = []
    for r in records:
        if (query_lower in r.get('last_name', '').lower() or
            query_lower in r.get('first_name', '').lower() or
            query_lower in r.get('email', '').lower() or
            query_lower in r.get('phone', '').lower()):
            results.append(r)
    return results

def get_enrollment_by_id(enrollment_id):
    """Получение заявки по ID"""
    records = get_records()
    for r in records:
        if r.get('id') == enrollment_id:
            return r
    return None

# ========== ФУНКЦИИ ДЛЯ ОТПРАВКИ ==========
def send_vk_message(peer_id, text, keyboard=None):
    """Отправка сообщения в VK"""
    url = "https://api.vk.com/method/messages.send"
    params = {
        'access_token': VK_TOKEN,
        'peer_id': peer_id,
        'message': text,
        'random_id': int(time.time() * 1000),
        'v': '5.199'
    }
    if keyboard:
        params['keyboard'] = keyboard
    
    try:
        response = requests.post(url, data=params, timeout=10)
        data = response.json()
        if 'response' in data:
            print(f"✅ Сообщение отправлено")
            return True
        else:
            print(f"❌ Ошибка VK: {data}")
            return False
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        return False

def get_main_keyboard():
    """Главная клавиатура бота"""
    return json.dumps({
        "one_time": False,
        "buttons": [
            [{"action": {"type": "text", "label": "📊 Статистика"}, "color": "primary"}],
            [{"action": {"type": "text", "label": "📋 Все заявки"}, "color": "primary"}],
            [{"action": {"type": "text", "label": "🆕 Новые заявки"}, "color": "positive"}],
            [{"action": {"type": "text", "label": "🔍 Поиск"}, "color": "secondary"}],
            [{"action": {"type": "text", "label": "📈 Топ направлений"}, "color": "secondary"}],
            [{"action": {"type": "text", "label": "📅 За неделю"}, "color": "secondary"}],
            [{"action": {"type": "text", "label": "📤 Экспорт"}, "color": "secondary"}],
            [{"action": {"type": "text", "label": "❓ Помощь"}, "color": "secondary"}]
        ]
    }, ensure_ascii=False)

def get_back_keyboard():
    """Клавиатура с кнопкой назад"""
    return json.dumps({
        "one_time": False,
        "buttons": [
            [{"action": {"type": "text", "label": "◀️ Главное меню"}, "color": "secondary"}]
        ]
    }, ensure_ascii=False)

def format_enrollment_message(record, index=None):
    """Форматирование одной заявки для сообщения"""
    emoji = DIRECTION_EMOJIS.get(record.get('direction', ''), "💃")
    
    created_at = record.get('created_at', '')
    if created_at:
        try:
            dt = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
            created_at = dt.strftime('%d.%m.%Y %H:%M')
        except:
            pass
    
    prefix = f"#{index} " if index else ""
    
    message = f"""{prefix}🆔 ID: {record.get('id')}
👤 {record.get('last_name', '')} {record.get('first_name', '')}
📧 {record.get('email', '-')}
📞 {record.get('phone', '-')}
{emoji} {record.get('direction', 'Не указано')}
📅 {created_at}
─────────────────────────────────"""
    
    return message

# ========== ОБРАБОТЧИКИ КОМАНД ==========
def handle_stats(peer_id):
    """Статистика заявок"""
    stats = get_stats()
    if not stats:
        send_vk_message(peer_id, "❌ Нет данных для статистики", get_back_keyboard())
        return
    
    message = f"""📊 СТАТИСТИКА ЗАЯВОК
━━━━━━━━━━━━━━━━━━━━━━━

📝 Общая статистика:
   • Всего записей: {stats['total']}
   • За сегодня: {stats['today']}
   • За неделю: {stats['week']}
   • За месяц: {stats['month']}

━━━━━━━━━━━━━━━━━━━━━━━
📈 ПО НАПРАВЛЕНИЯМ:
"""
    
    sorted_directions = sorted(stats['by_direction'].items(), key=lambda x: x[1], reverse=True)
    for direction, count in sorted_directions[:10]:
        percent = (count / stats['total'] * 100) if stats['total'] > 0 else 0
        emoji = DIRECTION_EMOJIS.get(direction, "💃")
        message += f"\n   {emoji} {direction}: {count} ({percent:.1f}%)"
    
    message += f"\n\n━━━━━━━━━━━━━━━━━━━━━━━\n📅 Данные актуальны на {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    
    send_vk_message(peer_id, message, get_back_keyboard())

def handle_all_enrollments(peer_id, page=1, per_page=5):
    """Все заявки с пагинацией"""
    records = get_records()
    if not records:
        send_vk_message(peer_id, "❌ Нет заявок", get_back_keyboard())
        return
    
    total = len(records)
    total_pages = (total + per_page - 1) // per_page
    start = (page - 1) * per_page
    end = start + per_page
    page_records = records[start:end]
    
    message = f"📋 ВСЕ ЗАЯВКИ — стр. {page}/{total_pages}\n"
    message += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    
    for i, record in enumerate(page_records, start=start + 1):
        message += format_enrollment_message(record, i) + "\n\n"
    
    message += f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    message += f"📊 Показано {len(page_records)} из {total} записей"
    
    # Клавиатура для пагинации
    keyboard_buttons = []
    
    if page > 1:
        keyboard_buttons.append([{"action": {"type": "text", "label": f"◀️ Назад ({page-1})"}, "color": "secondary"}])
    if page < total_pages:
        keyboard_buttons.append([{"action": {"type": "text", "label": f"Вперёд ({page+1}) ▶️"}, "color": "secondary"}])
    
    keyboard_buttons.append([{"action": {"type": "text", "label": "◀️ Главное меню"}, "color": "secondary"}])
    
    keyboard_json = json.dumps({"one_time": False, "buttons": keyboard_buttons}, ensure_ascii=False)
    
    send_vk_message(peer_id, message, keyboard_json)

def handle_new_enrollments(peer_id):
    """Новые заявки (необработанные)"""
    records = get_records()
    global last_processed_id
    
    if not records:
        send_vk_message(peer_id, "❌ Нет заявок", get_back_keyboard())
        return
    
    if last_processed_id:
        new_records = [r for r in records if r['id'] > last_processed_id]
    else:
        new_records = records[:10]
    
    if not new_records:
        send_vk_message(peer_id, "🆕 Нет новых заявок!\n\n✅ Все заявки обработаны", get_back_keyboard())
        return
    
    message = f"🆕 НОВЫЕ ЗАЯВКИ — {len(new_records)} шт.\n"
    message += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    
    for i, record in enumerate(new_records[:10], 1):
        message += format_enrollment_message(record, i) + "\n\n"
    
    if len(new_records) > 10:
        message += f"📌 ... и ещё {len(new_records) - 10} заявок\n"
    
    message += f"\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    message += f"🆔 Последний обработанный ID: {last_processed_id or 'Нет'}"
    
    send_vk_message(peer_id, message, get_back_keyboard())

def handle_search(peer_id, query=None):
    """Поиск заявок"""
    if not query:
        keyboard = json.dumps({
            "one_time": True,
            "buttons": [[{"action": {"type": "text", "label": "◀️ Отмена"}, "color": "secondary"}]]
        }, ensure_ascii=False)
        send_vk_message(peer_id, "🔍 ПОИСК ЗАЯВОК\n\nВведите текст для поиска (имя, email или телефон):", keyboard)
        return
    
    results = search_enrollments(query)
    
    if not results:
        send_vk_message(peer_id, f"🔍 По запросу '{query}' ничего не найдено.", get_back_keyboard())
        return
    
    message = f"🔍 РЕЗУЛЬТАТЫ ПОИСКА — найдено {len(results)}\n"
    message += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    
    for i, record in enumerate(results[:10], 1):
        message += format_enrollment_message(record, i) + "\n\n"
    
    if len(results) > 10:
        message += f"📌 ... и ещё {len(results) - 10} результатов"
    
    send_vk_message(peer_id, message, get_back_keyboard())

def handle_top_directions(peer_id):
    """Топ популярных направлений"""
    stats = get_stats()
    if not stats or not stats['by_direction']:
        send_vk_message(peer_id, "📈 Пока нет данных по направлениям", get_back_keyboard())
        return
    
    sorted_directions = sorted(stats['by_direction'].items(), key=lambda x: x[1], reverse=True)
    total = sum(stats['by_direction'].values())
    
    message = "📈 ТОП ПОПУЛЯРНЫХ НАПРАВЛЕНИЙ\n"
    message += "━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    
    medals = ["🥇", "🥈", "🥉"]
    for i, (direction, count) in enumerate(sorted_directions[:10], 1):
        percent = (count / total * 100) if total > 0 else 0
        emoji = DIRECTION_EMOJIS.get(direction, "💃")
        
        if i <= 3:
            prefix = medals[i-1]
        else:
            prefix = f"{i}."
        
        # Полоса прогресса
        bar_length = int(percent / 2)
        bar = "█" * bar_length + "░" * (25 - bar_length)
        
        message += f"{prefix} {emoji} {direction}\n"
        message += f"   {bar} {count} ({percent:.1f}%)\n\n"
    
    message += f"📊 Всего направлений: {len(sorted_directions)}"
    
    send_vk_message(peer_id, message, get_back_keyboard())

def handle_weekly(peer_id):
    """Заявки за неделю по дням"""
    records = get_records()
    if not records:
        send_vk_message(peer_id, "❌ Нет данных", get_back_keyboard())
        return
    
    daily = defaultdict(int)
    cutoff = datetime.now() - timedelta(days=7)
    
    for record in records:
        created_at = record.get('created_at', '')
        if created_at:
            try:
                date = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                if date >= cutoff:
                    daily[date.strftime('%d.%m')] += 1
            except:
                pass
    
    if not daily:
        send_vk_message(peer_id, "📅 Нет заявок за последнюю неделю", get_back_keyboard())
        return
    
    message = "📅 ДИНАМИКА ЗА НЕДЕЛЮ\n"
    message += "━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    
    max_count = max(daily.values()) if daily else 1
    for date in sorted(daily.keys(), reverse=True):
        count = daily[date]
        bar_length = int(count / max_count * 20) if max_count > 0 else 0
        bar = "█" * bar_length + "░" * (20 - bar_length)
        message += f"{date}  {bar}  {count} зап.\n"
    
    message += f"\n━━━━━━━━━━━━━━━━━━━━━━━\n📊 Всего за неделю: {sum(daily.values())} заявок"
    
    send_vk_message(peer_id, message, get_back_keyboard())

def handle_export(peer_id):
    """Экспорт заявок в CSV"""
    records = get_records()
    if not records:
        send_vk_message(peer_id, "❌ Нет данных для экспорта", get_back_keyboard())
        return
    
    export_text = "DanceFlow - Экспорт заявок\n"
    export_text += f"Дата экспорта: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}\n"
    export_text += f"Всего заявок: {len(records)}\n"
    export_text += "=" * 50 + "\n\n"
    export_text += "ID;Фамилия;Имя;Email;Телефон;Направление;Дата\n"
    
    for record in records:
        export_text += f"{record.get('id')};"
        export_text += f"{record.get('last_name', '')};"
        export_text += f"{record.get('first_name', '')};"
        export_text += f"{record.get('email', '-')};"
        export_text += f"{record.get('phone', '-')};"
        export_text += f"{record.get('direction', '-')};"
        export_text += f"{record.get('created_at', '-')}\n"
    
    if len(export_text) > 4000:
        parts = [export_text[i:i+4000] for i in range(0, len(export_text), 4000)]
        for i, part in enumerate(parts):
            title = f"📤 ЭКСПОРТ ЗАЯВОК (часть {i+1}/{len(parts)})\n\n"
            send_vk_message(peer_id, title + part, get_back_keyboard() if i == len(parts)-1 else None)
    else:
        send_vk_message(peer_id, "📤 ЭКСПОРТ ЗАЯВОК\n\n" + export_text, get_back_keyboard())

def handle_help(peer_id):
    """Помощь по командам"""
    message = """❓ ПОМОЩЬ ПО КОМАНДАМ
━━━━━━━━━━━━━━━━━━━━━━━

📊 Статистика — общая статистика заявок
📋 Все заявки — список всех заявок
🆕 Новые заявки — только новые записи
🔍 Поиск — поиск по имени/email/телефону
ID 123 — получить заявку по ID

📈 Топ направлений — популярные стили
📅 За неделю — динамика по дням

📤 Экспорт — выгрузить все данные в CSV
❓ Помощь — эта справка

━━━━━━━━━━━━━━━━━━━━━━━
✨ Бот автоматически проверяет новые записи каждые 10 секунд"""
    
    send_vk_message(peer_id, message, get_main_keyboard())

def handle_enrollment_by_id(peer_id, enrollment_id):
    """Получение заявки по ID"""
    record = get_enrollment_by_id(enrollment_id)
    if not record:
        send_vk_message(peer_id, f"❌ Заявка с ID {enrollment_id} не найдена", get_back_keyboard())
        return
    
    message = f"🔍 ЗАЯВКА #{enrollment_id}\n"
    message += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    message += format_enrollment_message(record)
    
    send_vk_message(peer_id, message, get_back_keyboard())

def handle_id_command(peer_id, text):
    """Обработка команды ID 123"""
    match = re.search(r'id\s+(\d+)', text.lower())
    if match:
        enrollment_id = int(match.group(1))
        handle_enrollment_by_id(peer_id, enrollment_id)
        return True
    return False

def handle_refresh(peer_id):
    """Принудительное обновление кэша"""
    global last_processed_id
    records = get_records(force_refresh=True)
    if records:
        last_processed_id = records[0]['id']
    send_vk_message(peer_id, "🔄 Кэш обновлён!\n\n✅ Последний ID: " + str(last_processed_id), get_main_keyboard())

# ========== ОСНОВНАЯ ЛОГИКА ==========
def check_new_records():
    """Проверка новых записей в Supabase"""
    global last_processed_id
    
    try:
        records = get_records()
        if not records:
            return
        
        if last_processed_id is None:
            last_processed_id = records[0]['id']
            print(f"✅ Инициализация. Последний ID: {last_processed_id}")
            send_vk_message(ADMIN_ID, "🤖 Бот DanceFlow запущен!\n\n✅ Автоматические уведомления активны.\n📊 Используйте /help для списка команд.", get_main_keyboard())
            return
        
        new_records = [r for r in records if r['id'] > last_processed_id]
        new_records.sort(key=lambda x: x['id'])
        
        for record in new_records:
            print(f"\n📝 Новая запись #{record['id']}")
            
            emoji = DIRECTION_EMOJIS.get(record.get('direction', ''), "💃")
            
            notification = f"""🔔 НОВАЯ ЗАПИСЬ!

👤 {record.get('last_name', '')} {record.get('first_name', '')}
📧 {record.get('email', '-')}
📞 {record.get('phone', '-')}
{emoji} {record.get('direction', 'Не указано')}
🆔 ID: #{record.get('id')}

💡 Используйте /all для просмотра всех заявок"""
            
            send_vk_message(ADMIN_ID, notification)
            
            # Отправка email клиенту
            send_confirmation_email(
                to_email=record.get('email'),
                first_name=record.get('first_name'),
                last_name=record.get('last_name'),
                phone=record.get('phone'),
                direction=record.get('direction', 'не выбрано')
            )
            
            last_processed_id = record['id']
            time.sleep(1)
            
    except Exception as e:
        print(f"❌ Ошибка: {e}")

def send_confirmation_email(to_email, first_name, last_name, phone, direction):
    """Отправка email клиенту через Mailo Post"""
    if not to_email:
        return False
    
    emoji = DIRECTION_EMOJIS.get(direction, "💃")
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head><meta charset="UTF-8"></head>
    <body style="font-family: Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #ec4899, #be185d); padding: 30px; text-align: center; border-radius: 16px 16px 0 0;">
                <h1 style="color: white;">💃 DanceFlow</h1>
                <p style="color: #fce7f3;">Школа танцев</p>
            </div>
            <div style="background: white; padding: 30px; border-radius: 0 0 16px 16px;">
                <h2 style="color: #ec4899;">Здравствуйте, {first_name} {last_name}!</h2>
                <p>Спасибо за запись на курс танцев в нашей школе!</p>
                <div style="background: #f9fafb; padding: 20px; border-radius: 12px; margin: 20px 0;">
                    <p><strong>📋 Ваши данные:</strong></p>
                    <p>📧 {to_email}</p>
                    <p>📞 {phone}</p>
                    <p>{emoji} <strong>Желаемое направление:</strong> {direction}</p>
                </div>
                <p>Наш менеджер свяжется с вами в ближайшее время.</p>
                <p>Ждём вас на танцполе! 🎉</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    url = "https://api.mailopost.ru/v1/email/messages"
    headers = {
        'Authorization': f'Bearer {MAILOPOST_API_KEY}',
        'Content-Type': 'application/json'
    }
    
    data = {
        'from_email': FROM_EMAIL,
        'from_name': FROM_NAME,
        'to': to_email,
        'subject': f'{emoji} {first_name}, вы записаны на {direction} в DanceFlow!',
        'html': html_content
    }
    
    try:
        response = requests.post(url, json=data, headers=headers, timeout=30)
        if response.status_code == 200:
            print(f"✅ Email отправлен на {to_email}")
            return True
        else:
            print(f"❌ Ошибка: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        return False

def get_longpoll_server():
    """Получение сервера для Long Poll"""
    if not GROUP_ID:
        print("❌ GROUP_ID не указан в .env")
        return None
    
    url = "https://api.vk.com/method/groups.getLongPollServer"
    params = {
        'access_token': VK_TOKEN,
        'group_id': GROUP_ID,
        'v': '5.199'
    }
    
    try:
        response = requests.get(url, params=params, timeout=30)
        data = response.json()
        
        if 'error' in data:
            print(f"Ошибка получения сервера: {data['error']['error_msg']}")
            return None
        
        return data['response']
    except Exception as e:
        print(f"Ошибка: {e}")
        return None

def handle_message(text, peer_id):
    """Обработка входящих сообщений"""
    text_lower = text.lower().strip()
    
    # Сохраняем состояние для поиска
    if hasattr(handle_message, 'search_mode') and handle_message.search_mode:
        handle_message.search_mode = False
        handle_search(peer_id, text)
        return
    
    # Обработка команды ID 123
    if handle_id_command(peer_id, text):
        return
    
    # Обработка пагинации
    if text_lower.startswith('вперёд'):
        try:
            page = int(text.split('(')[1].split(')')[0])
            handle_all_enrollments(peer_id, page)
        except:
            handle_all_enrollments(peer_id)
        return
    
    if text_lower.startswith('назад'):
        try:
            page = int(text.split('(')[1].split(')')[0])
            handle_all_enrollments(peer_id, page)
        except:
            handle_all_enrollments(peer_id)
        return
    
    # Основные команды
    if text_lower in ['/start', 'привет', 'начать', 'меню', 'главное меню', '◀️ главное меню']:
        send_vk_message(peer_id, "✨ Добро пожаловать в DanceFlow бот!\n\nВыберите действие:", get_main_keyboard())
    
    elif text_lower in ['📊 статистика', '/stats']:
        handle_stats(peer_id)
    
    elif text_lower in ['📋 все заявки', '/all']:
        handle_all_enrollments(peer_id)
    
    elif text_lower in ['🆕 новые заявки', '/new']:
        handle_new_enrollments(peer_id)
    
    elif text_lower in ['🔍 поиск', '/search']:
        handle_message.search_mode = True
        keyboard = json.dumps({
            "one_time": True,
            "buttons": [[{"action": {"type": "text", "label": "◀️ Отмена"}, "color": "secondary"}]]
        }, ensure_ascii=False)
        send_vk_message(peer_id, "🔍 Введите текст для поиска:", keyboard)
    
    elif text_lower in ['◀️ отмена']:
        handle_message.search_mode = False
        send_vk_message(peer_id, "Поиск отменён.", get_main_keyboard())
    
    elif text_lower in ['📈 топ направлений', '/top']:
        handle_top_directions(peer_id)
    
    elif text_lower in ['📅 за неделю', '/week']:
        handle_weekly(peer_id)
    
    elif text_lower in ['📤 экспорт', '/export']:
        handle_export(peer_id)
    
    elif text_lower in ['❓ помощь', '/help']:
        handle_help(peer_id)
    
    elif text_lower in ['🔄 обновить', '/refresh']:
        handle_refresh(peer_id)
    
    else:
        send_vk_message(peer_id, "❌ Неизвестная команда.\n\nИспользуйте /help для списка команд или кнопки меню.", get_main_keyboard())

# ========== ЗАПУСК БОТА ==========
def main():
    """Главная функция"""
    print("=" * 60)
    print("🤖 VK БОТ DANCEFLOW v2.0")
    print("=" * 60)
    print("\n📋 Доступные команды:")
    print("   📊 Статистика")
    print("   📋 Все заявки")
    print("   🆕 Новые заявки")
    print("   🔍 Поиск")
    print("   📈 Топ направлений")
    print("   📅 За неделю")
    print("   📤 Экспорт")
    print("   ❓ Помощь")
    print("=" * 60)
    
    if not VK_TOKEN:
        print("❌ VK_GROUP_TOKEN не указан в .env")
        return
    
    if not ADMIN_ID:
        print("❌ ADMIN_VK_ID не указан в .env")
        return
    
    if not GROUP_ID:
        print("⚠️ GROUP_ID не указан, Long Poll может не работать")
    
    # Инициализация
    records = get_records()
    global last_processed_id
    if records:
        last_processed_id = records[0]['id']
        print(f"✅ Последний ID записи: {last_processed_id}")
    
    print("✅ Бот запущен!")
    print(f"👤 Админ VK ID: {ADMIN_ID}")
    print("🔄 Проверка новых записей каждые 10 секунд...")
    print("=" * 60)
    
    # Отправляем приветствие
    send_vk_message(ADMIN_ID, "🤖 Бот DanceFlow запущен!\n\n✅ Автоматические уведомления активны.\n📊 Используйте /help для списка команд.", get_main_keyboard())
    
    # Основной цикл
    last_check = 0
    handle_message.search_mode = False
    last_ts = None
    last_key = None
    last_server = None
    
    while True:
        try:
            current_time = time.time()
            
            # Проверка новых записей
            if current_time - last_check >= 10:
                check_new_records()
                last_check = current_time
            
            # Получение Long Poll сервера
            if not last_server or not last_key or not last_ts:
                server_data = get_longpoll_server()
                if server_data:
                    last_server = server_data['server']
                    last_key = server_data['key']
                    last_ts = server_data['ts']
            
            if last_server and last_key and last_ts:
                # Запрос к Long Poll
                lp_url = f"{last_server}?act=a_check&key={last_key}&ts={last_ts}&wait=25"
                lp_response = requests.get(lp_url, timeout=30)
                lp_data = lp_response.json()
                
                if 'failed' in lp_data:
                    if lp_data['failed'] == 1:
                        last_ts = lp_data['ts']
                    else:
                        last_server = None
                        last_key = None
                        last_ts = None
                else:
                    last_ts = lp_data['ts']
                    
                    # Обработка обновлений
                    for update in lp_data.get('updates', []):
                        if update.get('type') == 'message_new':
                            message_obj = update.get('object', {}).get('message', {})
                            text = message_obj.get('text', '')
                            peer_id = message_obj.get('peer_id')
                            from_id = message_obj.get('from_id')
                            
                            # Проверяем, что сообщение от админа
                            if str(from_id) == ADMIN_ID and text:
                                handle_message(text, peer_id)
            
            time.sleep(1)
            
        except KeyboardInterrupt:
            print("\n👋 Бот остановлен")
            break
        except Exception as e:
            print(f"❌ Ошибка: {e}")
            time.sleep(5)

if __name__ == "__main__":
    main()