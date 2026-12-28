import os
import csv
import io
import sqlite3
import secrets
import string
import logging
from datetime import datetime, timezone

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from dotenv import load_dotenv
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler,
    ContextTypes, filters,
)

load_dotenv()

TOKEN = os.getenv('BOT_TOKEN')
ADMIN_IDS = {int(x) for x in os.getenv('ADMIN_IDS', '').split(',') if x.strip().isdigit()}
DB_PATH = os.getenv('DB_PATH', 'tournament.db')
TOURNAMENT_NAME = os.getenv('TOURNAMENT_NAME', 'Mobile Legends: Bang Bang')
logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS teams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            code TEXT NOT NULL UNIQUE,
            captain_id INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )''')
        c.execute('''CREATE TABLE IF NOT EXISTS players (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            full_name TEXT NOT NULL,
            team_id INTEGER NOT NULL REFERENCES teams(id),
            joined_at TEXT NOT NULL
        )''')
        c.execute('''CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )''')
        c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('registration_open','1')")


def registration_open():
    with db() as c:
        row = c.execute("SELECT value FROM settings WHERE key='registration_open'").fetchone()
        return bool(row and row['value'] == '1')


def get_player(user_id):
    with db() as c:
        return c.execute('''SELECT p.*, t.name AS team_name, t.code, t.captain_id
            FROM players p JOIN teams t ON t.id=p.team_id WHERE p.user_id=?''', (user_id,)).fetchone()


def team_members(team_id):
    with db() as c:
        return c.execute('SELECT * FROM players WHERE team_id=? ORDER BY joined_at', (team_id,)).fetchall()


def main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton('➕ Создать команду', callback_data='create')],
        [InlineKeyboardButton('🔑 Вступить по коду', callback_data='join')],
        [InlineKeyboardButton('👥 Моя команда', callback_data='myteam')],
        [InlineKeyboardButton('📋 Список команд', callback_data='teams'),
         InlineKeyboardButton('🏆 О турнире', callback_data='info')],
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = (f'🏆 *{TOURNAMENT_NAME} — регистрация команд*\n\n'
            'Здесь можно создать команду или присоединиться к уже существующей.\n'
            'В каждой команде — не более *5 игроков*.')
    await update.message.reply_text(text, parse_mode='Markdown', reply_markup=main_keyboard())


async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    user = q.from_user
    action = q.data

    if action == 'create':
        if not registration_open():
            await q.message.reply_text('Регистрация сейчас закрыта.')
            return
        if get_player(user.id):
            await q.message.reply_text('Ты уже состоишь в команде. Открой «Моя команда».')
            return
        context.user_data['waiting'] = 'team_name'
        await q.message.reply_text('Напиши название своей команды.')
    elif action == 'join':
        if not registration_open():
            await q.message.reply_text('Регистрация сейчас закрыта.')
            return
        if get_player(user.id):
            await q.message.reply_text('Ты уже состоишь в команде. Сначала выйди из неё командой /leave.')
            return
        context.user_data['waiting'] = 'join_code'
        await q.message.reply_text('Введи код приглашения, который дал капитан команды (например, MLBB-7K92QX).')
    elif action == 'myteam':
        await show_my_team(q.message, user.id)
    elif action == 'teams':
        await show_teams(q.message)
    elif action == 'info':
        status = 'открыта' if registration_open() else 'закрыта'
        await q.message.reply_text(
            f'🏆 *{TOURNAMENT_NAME}*\nМаксимум игроков в команде: *5*\n'
            f'Статус регистрации: *{status}*\n\n'
            'Капитан создаёт команду и передаёт её код остальным игрокам.',
            parse_mode='Markdown', reply_markup=main_keyboard())


async def show_my_team(message, user_id):
    p = get_player(user_id)
    if not p:
        await message.reply_text('Ты пока не состоишь в команде.', reply_markup=main_keyboard())
        return
    members = team_members(p['team_id'])
    lines = [f"👥 *{p['team_name']}*", f"Код команды: `{p['code']}`", f'Состав ({len(members)}/5):']
    for i, m in enumerate(members, 1):
        captain = ' 👑' if m['user_id'] == p['captain_id'] else ''
        handle = '@' + m['username'] if m['username'] else m['full_name']
        lines.append(f'{i}. {handle}{captain}')
    await message.reply_text('\n'.join(lines), parse_mode='Markdown', reply_markup=main_keyboard())


async def show_teams(message):
    with db() as c:
        teams = c.execute('''SELECT t.id,t.name,COUNT(p.user_id) AS n FROM teams t
            LEFT JOIN players p ON p.team_id=t.id GROUP BY t.id ORDER BY t.name''').fetchall()
    if not teams:
        await message.reply_text('Пока нет зарегистрированных команд.', reply_markup=main_keyboard())
        return
    lines = ['📋 *Зарегистрированные команды*']
    for t in teams:
        lines.append(f"• {t['name']} — {t['n']}/5")
    await message.reply_text('\n'.join(lines), parse_mode='Markdown', reply_markup=main_keyboard())


def make_code():
    alphabet = string.ascii_uppercase + string.digits
    return 'MLBB-' + ''.join(secrets.choice(alphabet) for _ in range(6))


async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state = context.user_data.get('waiting')
    if not state:
        return
    user = update.effective_user
    value = update.message.text.strip()
    if state == 'team_name':
        if not registration_open():
            context.user_data.pop('waiting', None)
            await update.message.reply_text('Регистрация закрыта.')
            return
        if get_player(user.id):
            context.user_data.pop('waiting', None)
            await update.message.reply_text('Ты уже состоишь в команде.')
            return
        if len(value) < 2 or len(value) > 32:
            await update.message.reply_text('Название должно содержать от 2 до 32 символов. Попробуй ещё раз.')
            return
        code = make_code()
        try:
            with db() as c:
                cur = c.execute('INSERT INTO teams(name,code,captain_id,created_at) VALUES(?,?,?,?)',
                                (value, code, user.id, datetime.now(timezone.utc).isoformat()))
                team_id = cur.lastrowid
                c.execute('INSERT INTO players(user_id,username,full_name,team_id,joined_at) VALUES(?,?,?,?,?)',
                          (user.id, user.username, user.full_name, team_id, datetime.now(timezone.utc).isoformat()))
            context.user_data.pop('waiting', None)
            await update.message.reply_text(
                f'✅ Команда *{value}* создана!\n\nТвой код приглашения: `{code}`\n'
                'Отправь его максимум четырём игрокам, чтобы они вступили в команду.\n'
                'Ты назначен капитаном 👑', parse_mode='Markdown', reply_markup=main_keyboard())
        except sqlite3.IntegrityError:
            await update.message.reply_text('Команда с таким названием уже существует. Введи другое название.')
    elif state == 'join_code':
        if not registration_open():
            context.user_data.pop('waiting', None)
            await update.message.reply_text('Регистрация закрыта.')
            return
        if get_player(user.id):
            context.user_data.pop('waiting', None)
            await update.message.reply_text('Ты уже состоишь в команде.')
            return
        with db() as c:
            normalized_code = value.upper().replace(' ', '')
            team = c.execute('SELECT * FROM teams WHERE code=?', (normalized_code,)).fetchone()
            if not team:
                await update.message.reply_text('Такой код не найден. Проверь его и отправь ещё раз.')
                return
            count = c.execute('SELECT COUNT(*) AS n FROM players WHERE team_id=?', (team['id'],)).fetchone()['n']
            if count >= 5:
                await update.message.reply_text('В этой команде уже 5 игроков. Она заполнена.')
                return
            c.execute('INSERT INTO players(user_id,username,full_name,team_id,joined_at) VALUES(?,?,?,?,?)',
                      (user.id, user.username, user.full_name, team['id'], datetime.now(timezone.utc).isoformat()))
        context.user_data.pop('waiting', None)
        await update.message.reply_text(f"✅ Ты вступил в команду *{team['name']}*!", parse_mode='Markdown', reply_markup=main_keyboard())


async def leave(update: Update, context: ContextTypes.DEFAULT_TYPE):
    p = get_player(update.effective_user.id)
    if not p:
        await update.message.reply_text('Ты не состоишь в команде.')
        return
    if p['captain_id'] == update.effective_user.id:
        await update.message.reply_text('Капитан не может выйти из команды. Передай капитанство или попроси администратора удалить команду.')
        return
    with db() as c:
        c.execute('DELETE FROM players WHERE user_id=?', (update.effective_user.id,))
    await update.message.reply_text('Ты вышел из команды.')


async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text('Эта команда доступна только администратору турнира.')
        return
    await update.message.reply_text(
        '⚙️ *Панель администратора*\n'
        '/close — закрыть регистрацию\n/open — открыть регистрацию\n'
        '/export — выгрузить список команд и игроков в CSV\n/stats — статистика',
        parse_mode='Markdown')


async def set_registration(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text('Нет доступа.')
        return
    value = '0' if update.message.text.startswith('/close') else '1'
    with db() as c:
        c.execute("INSERT INTO settings(key,value) VALUES('registration_open',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (value,))
    await update.message.reply_text('Регистрация закрыта.' if value == '0' else 'Регистрация открыта.')


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text('Нет доступа.')
        return
    with db() as c:
        teams = c.execute('SELECT COUNT(*) n FROM teams').fetchone()['n']
        players = c.execute('SELECT COUNT(*) n FROM players').fetchone()['n']
    await update.message.reply_text(f'Команд: {teams}\nИгроков: {players}\nСвободных мест: {teams * 5 - players}')


async def export_csv(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text('Нет доступа.')
        return
    with db() as c:
        rows = c.execute('''SELECT t.name AS team,p.full_name,p.username,p.user_id,
            CASE WHEN p.user_id=t.captain_id THEN 'Да' ELSE 'Нет' END AS captain
            FROM teams t JOIN players p ON p.team_id=t.id ORDER BY t.name,p.joined_at''').fetchall()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(['Команда', 'Имя', 'Telegram username', 'Telegram user ID', 'Капитан'])
    for r in rows:
        writer.writerow([r['team'], r['full_name'], r['username'] or '', r['user_id'], r['captain']])
    data = io.BytesIO(buf.getvalue().encode('utf-8-sig'))
    data.name = 'mlbb_tournament_players.csv'
    await update.message.reply_document(data, caption='Список зарегистрированных команд и игроков.')


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    log.exception('Unhandled error: %s', context.error)


def main():
    if not TOKEN:
        raise SystemExit('Укажи BOT_TOKEN в переменных окружения. См. README.md')
    init_db()
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler('start', start))
    app.add_handler(CommandHandler('leave', leave))
    app.add_handler(CommandHandler('admin', admin))
    app.add_handler(CommandHandler('open', set_registration))
    app.add_handler(CommandHandler('close', set_registration))
    app.add_handler(CommandHandler('stats', stats))
    app.add_handler(CommandHandler('export', export_csv))
    app.add_handler(CallbackQueryHandler(menu))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    app.add_error_handler(error_handler)
    log.info('MLBB Tournament Bot started')
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()
