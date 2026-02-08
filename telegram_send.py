"""
Читает текст из .txt файла и отправляет его в приватный Telegram-чат через бота.

Секреты берутся из .env: TG_BOT_TOKEN, TG_CHAT_ID.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv


def parse_args() -> argparse.Namespace:
    """Парсит путь к .txt файлу.

    Почему: один обязательный аргумент — минимально, но достаточно для задачи.
    """
    parser = argparse.ArgumentParser(description="Отправка текста в Telegram-чат")
    parser.add_argument("file", help="Путь к .txt файлу с сообщением")
    return parser.parse_args()


def read_text(file_path: str) -> str:
    """Читает содержимое файла в строку.

    Почему: Telegram API принимает текст, нам нужен простой способ загрузить его
    без UI.
    """
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Файл не найден: {file_path}")
    return path.read_text(encoding="utf-8")


def send_message(token: str, chat_id: str, text: str) -> None:
    """Отправляет сообщение через Telegram Bot API.

    Почему: используем прямой HTTP запрос без зависимостей от фреймворков.
    Оборачиваем сетевые ошибки, чтобы видеть корень проблемы.
    """
    api_url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": text}
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.post(api_url, json=payload)
            response.raise_for_status()
            data = response.json()
            if not data.get("ok"):
                raise RuntimeError(f"Telegram API error: {data}")
    except httpx.RequestError as exc:
        raise SystemExit(f"Не удалось подключиться к Telegram API: {exc}") from exc


def main() -> None:
    """Точка входа: грузит .env, читает текст, шлёт в чат."""
    load_dotenv()
    args = parse_args()
    text = read_text(args.file)

    token = os.getenv("TG_BOT_TOKEN")
    chat_id = os.getenv("TG_CHAT_ID")
    if not token or not chat_id:
        raise SystemExit("TG_BOT_TOKEN и TG_CHAT_ID должны быть заданы в .env")

    send_message(token, chat_id, text)
    print("Сообщение отправлено")


if __name__ == "__main__":
    main()
