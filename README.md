# MLBB Tournament Telegram Bot

Telegram bot for Mobile Legends: Bang Bang team registration. Each team is limited to five players: one captain and up to four invited teammates. This is the captain-creates-a-team flow (option 1).

## Features
- Create a team (captain is registered automatically)
- Join a team using its invitation code in the `MLBB-XXXXXX` format
- One team per Telegram account
- Team roster and public team list
- Registration open/close controls for admins
- Admin statistics and CSV export
- SQLite storage

## Setup

1. In Telegram, open **@BotFather**, send `/newbot`, follow the prompts, and copy the token.
2. Install Python 3.10+.
3. Install dependencies:

   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
   pip install -r requirements.txt
   ```

4. Set environment variables. Copy `.env.example` to `.env` and set:
   - `BOT_TOKEN`: token from BotFather
   - `ADMIN_IDS`: your numeric Telegram user ID (get it from a user-info bot); multiple IDs separated by commas
   - `TOURNAMENT_NAME`: displayed tournament name

   The bot loads these values from `.env` automatically.

5. Run:

   ```bash
   python bot.py
   ```

Keep the process running on a computer or server. The SQLite database `tournament.db` is created automatically in the working directory.

## Commands
- `/start` — main menu
- Captain chooses **Create a team**, enters a team name, and receives a unique invitation code (`MLBB-XXXXXX`).
- Up to four other players choose **Join by code** and enter that code.
- `/leave` — leave a team (captains cannot leave)
- `/admin` — show admin commands
- `/open` and `/close` — open/close registration (admins)
- `/stats` — registration statistics (admins)
- `/export` — download CSV roster (admins)

## Notes
The bot does not create the Telegram bot account or host itself. You must create it with BotFather and run this program on an always-on computer/server. Back up `tournament.db` regularly.
