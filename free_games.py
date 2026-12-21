#!/usr/bin/env python3
"""Бесплатные игры Steam и Epic → Discord (через вебхук).

Источник данных — пакет navig-games (PyPI): его модули ``engine.sources.epic``
и ``engine.sources.steam``. Скрипт находит игры, которые раздают бесплатно
прямо сейчас, сравнивает их с уже отправленными (``state.json``) и публикует
новинки в Discord embed-карточками. Никакого сервера и бота не нужно —
только URL вебхука канала (переменная окружения ``DISCORD_WEBHOOK_URL``).
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

import requests

log = logging.getLogger("free_games")

ROOT = Path(__file__).resolve().parent
DEFAULT_STATE_FILE = ROOT / "state.json"

REQUEST_TIMEOUT = 25
WEBHOOK_MAX_ATTEMPTS = 3

# Магазины: страна/локаль для источников. Epic отдаёт цены в USD, Steam ищем в US-регионе.
COUNTRY = "US"
EPIC_LOCALE = "en-US"
STEAM_CC = "us"

STORE_NAMES = {"epic": "Epic Games Store", "steam": "Steam"}
STORE_COLORS = {"epic": 0x0074E4, "steam": 0x66C0F4}
STORE_ORDER = {"epic": 0, "steam": 1}
DEFAULT_COLOR = 0x95A5A6

WEBHOOK_USERNAME = "Бесплатные игры"
EMBED_FOOTER = "Бесплатные игры · Steam и Epic · данные: navig-games"
MAX_DESCRIPTION = 400

# Steam показывает сроки акций в тихоокеанском времени; нужен только для
# текстового запасного разбора (основной путь — epoch-метка free_to_keep_ends).
STEAM_TZ = ZoneInfo("America/Los_Angeles")

STEAM_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/127.0 Safari/537.36"
    ),
    # Обход возрастного гейта, чтобы страница игры всегда отдавала блок покупки.
    "Cookie": "birthtime=283993201; wants_mature_content=1; lastagecheckage=1-0-1980",
    "Accept-Language": "en-US,en;q=0.9",
}

# В JSON покупки на странице Steam: ...&quot;free_to_keep_ends&quot;:1799085600,...
_STEAM_ENDS_JSON_RE = re.compile(r'free_to_keep_ends(?:&quot;|")\s*:\s*(\d+)')
_STEAM_ENDS_TEXT_RE = re.compile(r"Free to keep when you get it before\s+(.+?)\.", re.I)
_STEAM_TEXT_FORMATS = (
    "%b %d, %Y @ %I:%M%p",
    "%B %d, %Y @ %I:%M%p",
    "%d %b, %Y @ %H:%M",
    "%d %B %Y @ %H:%M",
)
_ZERO_PRICE_RE = re.compile(
    r"^(?:[$€£₽]\s*)?0+(?:[.,]0+)?(?:\s*[$€£₽])?$|^(?:free|бесплатно|n/?a|-|—)$",
    re.I,
)


class WebhookError(RuntimeError):
    """Discord не принял сообщение."""


@dataclass
class Offer:
    """Одна активная раздача, приведённая к общему виду."""

    key: str
    store: str
    title: str
    url: str
    image: str = ""
    description: str = ""
    original_price: str = ""
    starts_at: datetime | None = None
    ends_at: datetime | None = None


# ---------------------------------------------------------------------------
# Разбор дат и длительностей
# ---------------------------------------------------------------------------


def parse_iso(value: Any) -> datetime | None:
    """ISO-8601 (``...Z`` тоже) → aware datetime в UTC; None, если не разобрать."""
    if not value:
        return None
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_steam_free_to_keep_ends(html: str) -> datetime | None:
    """Срок окончания Steam-раздачи free-to-keep из HTML страницы игры.

    Основной путь — epoch-метка ``free_to_keep_ends`` в данных покупки (она не
    зависит от часового пояса). Запасной — текст «Free to keep when you get it
    before Jan 4, 2027 @ 10:00am» (время тихоокеанское).
    """
    html = html or ""
    match = _STEAM_ENDS_JSON_RE.search(html)
    if match:
        try:
            ts = int(match.group(1))
            if ts > 0:
                return datetime.fromtimestamp(ts, tz=timezone.utc)
        except (ValueError, OverflowError, OSError):
            pass

    match = _STEAM_ENDS_TEXT_RE.search(html)
    if match:
        raw = " ".join(match.group(1).replace("\xa0", " ").split())
        for fmt in _STEAM_TEXT_FORMATS:
            try:
                dt = datetime.strptime(raw, fmt).replace(tzinfo=STEAM_TZ)
                return dt.astimezone(timezone.utc)
            except ValueError:
                continue
    return None


def fetch_steam_ends_at(appid: str) -> datetime | None:
    """Срок окончания раздачи для Steam-приложения (None, если не нашли)."""
    if not appid or not str(appid).isdigit():
        return None
    try:
        resp = requests.get(
            f"https://store.steampowered.com/app/{appid}/",
            params={"cc": STEAM_CC, "l": "english"},
            headers=STEAM_HEADERS,
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        log.warning("Steam: не удалось открыть страницу appid %s: %s", appid, exc)
        return None
    ends = parse_steam_free_to_keep_ends(resp.text)
    if ends is None:
        log.warning("Steam: на странице appid %s не найден срок раздачи", appid)
    return ends


def plural_ru(n: int, one: str, few: str, many: str) -> str:
    n = abs(n)
    if 11 <= n % 100 <= 14:
        return many
    if n % 10 == 1:
        return one
    if 2 <= n % 10 <= 4:
        return few
    return many


def human_duration(seconds: float) -> str:
    """Секунды → «7 дней», «1 день 4 ч», «3 ч 20 мин», «45 мин»."""
    total = max(0, int(seconds))
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    parts: list[str] = []
    if days:
        parts.append(f"{days} {plural_ru(days, 'день', 'дня', 'дней')}")
    if hours:
        parts.append(f"{hours} ч")
    if not days and minutes and not hours:
        parts.append(f"{minutes} мин")
    return " ".join(parts) or "меньше минуты"


def discord_ts(dt: datetime, style: str = "f") -> str:
    """Тimestamp-разметка Discord: показывается у каждого в его часовом поясе и языке."""
    return f"<t:{int(dt.timestamp())}:{style}>"


# ---------------------------------------------------------------------------
# Источники (navig-games)
# ---------------------------------------------------------------------------


def offers_from_epic() -> list[Offer]:
    """Текущие бесплатные игры Epic по данным navig-games."""
    from navig_games.engine.sources import epic as epic_src

    data = epic_src.fetch_free_games(country=COUNTRY, locale=EPIC_LOCALE)
    offers: list[Offer] = []
    for game in data.get("current", []):
        offers.append(
            Offer(
                key=game.key,
                store="epic",
                title=game.title,
                url=game.url,
                image=game.image,
                description=game.description,
                original_price=game.original_price,
                starts_at=parse_iso(game.starts_at),
                ends_at=parse_iso(game.ends_at),
            )
        )
    return offers


def offers_from_steam() -> list[Offer]:
    """Текущие Steam-раздачи free-to-keep по данным navig-games (+ срок со страницы)."""
    from navig_games.engine.sources import steam as steam_src

    offers: list[Offer] = []
    for game in steam_src.free_to_keep(cc=STEAM_CC, use_cache=False, raise_on_error=True):
        offers.append(
            Offer(
                key=game.key,
                store="steam",
                title=game.title,
                url=game.url,
                image=game.image,
                original_price=game.original_price,
                starts_at=None,
                ends_at=fetch_steam_ends_at(str(game.slug)),
            )
        )
    return offers


def collect_offers() -> tuple[list[Offer], list[str]]:
    """Все активные раздачи Steam и Epic + список ошибок источников."""
    offers: list[Offer] = []
    errors: list[str] = []
    for store, loader in (("epic", offers_from_epic), ("steam", offers_from_steam)):
        try:
            offers.extend(loader())
        except Exception as exc:  # noqa: BLE001 — сбой одного магазина не должен ронять второй
            log.exception("Не удалось получить список игр (%s)", store)
            errors.append(f"{store}: {exc}")
    return offers, errors


# ---------------------------------------------------------------------------
# Состояние (какие раздачи уже отправлены)
# ---------------------------------------------------------------------------


def load_state(path: Path) -> dict[str, dict[str, Any]]:
    """state.json → словарь отправленных раздач. Нет файла — значит, ещё ничего не слали."""
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Не удалось прочитать {path}: {exc}") from exc
    sent = data.get("sent") if isinstance(data, dict) else None
    if not isinstance(sent, dict):
        raise RuntimeError(f"{path}: неожиданный формат файла состояния")
    return sent


def save_state(path: Path, sent: dict[str, dict[str, Any]], now: datetime) -> None:
    payload = {"last_run": now.isoformat(), "sent": sent}
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    tmp.replace(path)


def is_new_offer(offer: Offer, sent: dict[str, dict[str, Any]]) -> bool:
    """Новая ли это раздача для канала.

    Тот же ключ с той же датой окончания — уже отправляли. Если дата окончания
    заметно другая (например, Steam через год снова раздаёт ту же игру), это
    новая раздача — сообщаем о ней ещё раз.
    """
    record = sent.get(offer.key)
    if record is None:
        return True
    old_end = parse_iso(record.get("ends_at"))
    if offer.ends_at and old_end and abs((offer.ends_at - old_end).total_seconds()) > 86400:
        return True
    return False


def select_new(offers: list[Offer], sent: dict[str, dict[str, Any]], now: datetime) -> list[Offer]:
    """Неотправленные и ещё не закончившиеся раздачи, ближайшие к окончанию — первыми."""
    fresh = [
        offer
        for offer in offers
        if is_new_offer(offer, sent) and (offer.ends_at is None or offer.ends_at > now)
    ]
    fresh.sort(
        key=lambda o: (
            o.ends_at is None,
            o.ends_at or now,
            STORE_ORDER.get(o.store, 99),
            o.title.casefold(),
        )
    )
    return fresh


# ---------------------------------------------------------------------------
# Embed-карточка
# ---------------------------------------------------------------------------


def truncate(text: str, limit: int) -> str:
    text = text or ""
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def clean_price(raw: str) -> str:
    """Старая цена для зачёркивания; пусто, если цена нулевая/неизвестна."""
    price = (raw or "").strip()
    if not price or _ZERO_PRICE_RE.match(price):
        return ""
    return price


def clean_description(text: str, title: str) -> str:
    desc = " ".join((text or "").split())
    if not desc or desc.casefold() == (title or "").strip().casefold():
        return ""
    return truncate(desc, MAX_DESCRIPTION)


def build_price_value(offer: Offer) -> str:
    was = clean_price(offer.original_price)
    if was:
        return f"~~{was}~~ → **бесплатно**"
    return "**бесплатно**"


def build_ends_field(offer: Offer) -> tuple[str, str]:
    """Поле «Раздаётся»: сколько длится акция и до какого момента."""
    name = "⏳ Раздаётся"
    if offer.ends_at is None:
        return name, "срок не указан — успейте забрать"
    value = f"до {discord_ts(offer.ends_at, 'f')} ({discord_ts(offer.ends_at, 'R')})"
    if offer.starts_at and offer.ends_at > offer.starts_at:
        total = human_duration((offer.ends_at - offer.starts_at).total_seconds())
        value = f"**{total}** · {value}"
    return name, value


def build_embed(offer: Offer, now: datetime) -> dict[str, Any]:
    store_name = STORE_NAMES.get(offer.store, offer.store)
    ends_name, ends_value = build_ends_field(offer)
    embed: dict[str, Any] = {
        "author": {"name": store_name},
        "title": truncate(offer.title, 256),
        "color": STORE_COLORS.get(offer.store, DEFAULT_COLOR),
        "fields": [
            {"name": "🛒 Магазин", "value": store_name, "inline": True},
            {"name": "💰 Цена", "value": build_price_value(offer), "inline": True},
            {"name": ends_name, "value": ends_value, "inline": False},
        ],
        "footer": {"text": EMBED_FOOTER},
        "timestamp": now.isoformat(),
    }
    if offer.url:
        embed["url"] = offer.url
    description = clean_description(offer.description, offer.title)
    if description:
        embed["description"] = description
    if offer.image:
        embed["image"] = {"url": offer.image}
    return embed


# ---------------------------------------------------------------------------
# Discord
# ---------------------------------------------------------------------------


def _retry_after(resp: requests.Response) -> float:
    """Сколько секунд подождать после 429 (из тела или заголовка Retry-After)."""
    try:
        data = resp.json()
        if isinstance(data, dict) and data.get("retry_after") is not None:
            return min(max(float(data["retry_after"]), 0.5), 30.0)
    except (ValueError, TypeError):
        pass
    try:
        return min(max(float(resp.headers.get("Retry-After", "")), 0.5), 30.0)
    except (TypeError, ValueError):
        return 3.0


def post_embed(
    webhook_url: str,
    embed: dict[str, Any],
    session: requests.Session | None = None,
) -> None:
    """Отправляет одну карточку в вебхук. Повторяет при 429/5xx/сетевых сбоях."""
    sess = session or requests.Session()
    payload = {
        "username": WEBHOOK_USERNAME,
        "embeds": [embed],
        "allowed_mentions": {"parse": []},  # никаких пингов, даже если в названии есть @
    }
    last_error = "нет попыток"
    for attempt in range(1, WEBHOOK_MAX_ATTEMPTS + 1):
        try:
            resp = sess.post(
                webhook_url,
                params={"wait": "true"},
                json=payload,
                headers={"User-Agent": "free-games-discord/1.0"},
                timeout=REQUEST_TIMEOUT,
            )
        except requests.RequestException as exc:
            last_error = f"сетевая ошибка: {exc}"
            if attempt < WEBHOOK_MAX_ATTEMPTS:
                time.sleep(2 * attempt)
            continue
        if 200 <= resp.status_code < 300:
            return
        if resp.status_code == 429 or 500 <= resp.status_code < 600:
            last_error = f"HTTP {resp.status_code}: {resp.text[:200]}"
            if attempt < WEBHOOK_MAX_ATTEMPTS:
                time.sleep(_retry_after(resp) if resp.status_code == 429 else 2 * attempt)
            continue
        raise WebhookError(f"Discord отклонил сообщение: HTTP {resp.status_code} {resp.text[:300]}")
    raise WebhookError(f"Не удалось отправить сообщение в Discord: {last_error}")


# ---------------------------------------------------------------------------
# Основной сценарий
# ---------------------------------------------------------------------------


def run(
    webhook_url: str,
    state_file: Path = DEFAULT_STATE_FILE,
    *,
    now: datetime | None = None,
    collect: Callable[[], tuple[list[Offer], list[str]]] = collect_offers,
    post: Callable[[str, dict[str, Any]], None] = post_embed,
) -> int:
    """Найти новые раздачи и отправить их. Возвращает код выхода процесса."""
    now = now or datetime.now(timezone.utc)
    if not webhook_url:
        raise WebhookError("Не задан DISCORD_WEBHOOK_URL — отправлять некуда.")

    sent = load_state(state_file)
    offers, errors = collect()
    fresh = select_new(offers, sent, now)
    log.info("Активных раздач: %d (Epic/Steam), новых: %d", len(offers), len(fresh))

    for offer in fresh:
        post(webhook_url, build_embed(offer, now))
        sent[offer.key] = {
            "title": offer.title,
            "store": offer.store,
            "sent_at": now.isoformat(),
            "ends_at": offer.ends_at.isoformat() if offer.ends_at else None,
        }
        save_state(state_file, sent, now)  # фиксируем каждую отправку сразу
        log.info(
            "Отправлено: [%s] %s (до %s)",
            offer.store,
            offer.title,
            offer.ends_at.isoformat() if offer.ends_at else "срок неизвестен",
        )

    if not fresh:
        log.info("Новых бесплатных игр нет.")
    save_state(state_file, sent, now)  # last_run — чтобы workflow коммитил активность
    for error in errors:
        log.error("Источник недоступен: %s", error)
    return 1 if errors else 0


def dry_run(state_file: Path, *, now: datetime | None = None) -> int:
    """Показать, что было бы отправлено, ничего не отправляя."""
    now = now or datetime.now(timezone.utc)
    sent = load_state(state_file)
    offers, errors = collect_offers()
    fresh = select_new(offers, sent, now)
    log.info("Активных раздач: %d, новых: %d", len(offers), len(fresh))
    for offer in fresh:
        log.info(
            "  [%s] %s — %s",
            offer.store,
            offer.title,
            offer.ends_at.isoformat() if offer.ends_at else "срок неизвестен",
        )
        log.info("    %s", json.dumps(build_embed(offer, now), ensure_ascii=False))
    return 1 if errors else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Бесплатные игры Steam и Epic → Discord (вебхук)")
    parser.add_argument(
        "--state",
        type=Path,
        default=Path(os.environ.get("STATE_FILE", str(DEFAULT_STATE_FILE))),
        help="файл состояния (по умолчанию state.json рядом со скриптом)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="только показать новые раздачи и карточки, ничего не отправлять",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    try:
        if args.dry_run:
            return dry_run(args.state)
        return run(os.environ.get("DISCORD_WEBHOOK_URL", "").strip(), args.state)
    except (WebhookError, RuntimeError) as exc:
        log.error("%s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
