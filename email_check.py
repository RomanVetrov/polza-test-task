"""
Best-effort проверка email-доменов.

Функции:
- DNS: ищем MX-записи домена.
- SMTP: пробуем короткий handshake RCPT TO без отправки письма.

Ограничения описаны в README: результат SMTP не гарантирует существование ящика.
"""

from __future__ import annotations

import argparse
import re
import smtplib
from dataclasses import dataclass
from typing import List, Optional

import dns.resolver
import dns.exception
from dotenv import load_dotenv

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass
class DomainResult:
    """Результат проверки одного адреса: домен, SMTP и деталь (какой MX/ошибка)."""
    email: str
    domain_status: str
    smtp_status: Optional[str] = None
    detail: Optional[str] = None


def parse_args() -> argparse.Namespace:
    """Парсит CLI аргументы: список email, путь к файлу, таймаут.

    Почему: даём два простых источника (файл или позиционные), чтобы быстро
    протестировать без подготовки БД. Таймаут общий, чтобы не зависнуть на
    медленных MX.
    """
    parser = argparse.ArgumentParser(
        description="Best-effort проверка email домена и SMTP без отправки письма"
    )
    parser.add_argument(
        "emails",
        nargs="*",
        help="Email-адреса через пробел, если не используете --file",
    )
    parser.add_argument(
        "-f",
        "--file",
        help="Путь к файлу со списком email (по одному на строку)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=8.0,
        help="Таймаут в секундах для DNS и SMTP (по умолчанию 8)",
    )
    return parser.parse_args()


def load_emails(args: argparse.Namespace) -> List[str]:
    """Возвращает список email из файла или из позиционных аргументов.

    Почему: файл удобен для большого списка, CLI — для быстрых проб.
    """
    if args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            return [line.strip() for line in f if line.strip()]
    if args.emails:
        return args.emails
    raise SystemExit("Укажите адреса через аргументы или файл --file")


def validate_email(email: str) -> bool:
    """Быстрая проверка формата адреса регуляркой.

    Почему: отсекаем явный мусор до сетевых запросов, экономим время.
    """
    return bool(EMAIL_REGEX.match(email))


def lookup_mx(domain: str, timeout: float) -> List[str]:
    """Ищет MX-записи домена и возвращает их по приоритету.

    Почему: MX — базовый критерий, без него SMTP нет смысла. Сортировка по
    preference следует стандарту DNS.
    """
    resolver = dns.resolver.Resolver()
    resolver.lifetime = timeout
    resolver.timeout = timeout
    answers = resolver.resolve(domain, "MX")
    # MX ответы имеют приоритет; сортируем по preference
    sorted_hosts = sorted(answers, key=lambda r: r.preference)
    return [str(record.exchange).rstrip(".") for record in sorted_hosts]


def smtp_probe(email: str, mx_hosts: List[str], timeout: float) -> tuple[str, str]:
    """Пробует RCPT TO на каждом MX. Возвращает (статус, хост).

    Почему: RCPT TO — минимальный шаг, который иногда говорит, есть ли ящик,
    при этом не шлём письмо. Идём по списку MX, чтобы попробовать резервные
    сервера; таймаут защищает от зависаний.
    """
    last_error: Optional[Exception] = None
    for host in mx_hosts:
        try:
            with smtplib.SMTP(host=host, port=25, timeout=timeout) as client:
                client.ehlo_or_helo_if_needed()
                client.mail("probe@example.com")
                code, _ = client.rcpt(email)
                if 200 <= code < 300:
                    return "SMTP: принято", host
                if 500 <= code < 600:
                    return "SMTP: отклонено (вероятно нет ящика)", host
                # 4xx и остальное считаем неопределённым
        except (smtplib.SMTPException, OSError) as exc:
            last_error = exc
            continue
    if last_error:
        return f"SMTP: не удалось проверить ({last_error})", mx_hosts[-1]
    return "SMTP: не удалось проверить", mx_hosts[-1]


def check_email(email: str, timeout: float) -> DomainResult:
    """Полный цикл проверки: формат, MX, SMTP. Возвращает DomainResult.

    Почему: сначала дешёвые проверки (регулярка), затем DNS, и только после
    этого более дорогой SMTP. Статусы адаптированы под ТЗ.
    """
    if not validate_email(email):
        return DomainResult(email=email, domain_status="некорректный формат адреса")

    domain = email.split("@", 1)[1]
    try:
        mx_hosts = lookup_mx(domain, timeout)
        if not mx_hosts:
            return DomainResult(email=email, domain_status="MX-записи отсутствуют или некорректны")
        smtp_status, host = smtp_probe(email, mx_hosts, timeout)
        return DomainResult(email=email, domain_status="домен валиден", smtp_status=smtp_status, detail=host)
    except dns.resolver.NXDOMAIN:
        return DomainResult(email=email, domain_status="домен отсутствует")
    except (
        dns.resolver.NoAnswer,
        dns.resolver.NoNameservers,
        dns.exception.Timeout,
    ) as exc:
        return DomainResult(email=email, domain_status="MX-записи отсутствуют или некорректны", detail=str(exc))


def main() -> None:
    """Точка входа: грузит .env (на будущее), парсит аргументы, печатает статусы."""
    load_dotenv()
    args = parse_args()
    emails = load_emails(args)

    for email in emails:
        result = check_email(email, timeout=args.timeout)
        detail_suffix = f" (через {result.detail})" if result.detail else ""
        smtp_part = f"; {result.smtp_status}" if result.smtp_status else ""
        print(f"{result.email} — {result.domain_status}{smtp_part}{detail_suffix}")


if __name__ == "__main__":
    main()
