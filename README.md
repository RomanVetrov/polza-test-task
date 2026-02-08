# Polza test task

## Запуск через uv
- Установка зависимостей уже описана в `uv.lock`; при необходимости: `uv sync`
- Активация среды не нужна: `uv run python email_check.py ...` / `uv run python telegram_send.py ...`

## email_check.py
- Что делает: проверяет домен email (MX) и делает best-effort SMTP RCPT TO без отправки письма.
- Вход: `uv run python email_check.py test@example.com other@domain.com` или `uv run python email_check.py -f emails.txt`
- Ключи: `--timeout 8` (сек) для DNS/SMTP.
- Выводит статусы: `домен отсутствует`, `MX-записи отсутствуют или некорректны`, `домен валиден; SMTP: ...`.
- Ограничения: многие почтовые сервера скрывают существование ящиков (greylisting, catch-all, tarpits). Даже `SMTP: принято` не гарантирует, что ящик есть. Таймауты и 4xx считаем «не удалось проверить».

## telegram_send.py
- Что делает: читает текст из .txt и отправляет в приватный чат через Telegram-бота.
- Настройка: заполнить `.env` (см. `.env.example`): `TG_BOT_TOKEN`, `TG_CHAT_ID`.
- Запуск: `uv run python telegram_send.py message.txt`.

## Архитектура и AI
- ARCHITECTURE.md — набросок дешёвой и отказоустойчивой схемы для outreach 1200 адресов.
- AI_STACK.md — кратко про используемый AI-стек.

## TODO / улучшения (опционально)
- Добавить запись результатов в CSV/JSON.
- Параллелить SMTP проверки с ограничением одновременных соединений.
- Больше логирования и метрик.
