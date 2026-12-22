# NOTES.md — база знаний проекта

> **Правило для ИИ-агентов (обязательно):** прочитай этот файл до начала работы.
> Когда закончил задачу и узнал что-то полезное (особенности API, грабли, команды,
> ссылки, принятые решения) — **дополни этот файл**: допиши запись в конец
> подходящего раздела или в «Журнал дополнений» в формате
> `- ГГГГ-ММ-ДД — что узнал/сделал (агент/модель, опционально)`.
> Не удаляй и не переписывай чужие записи; устаревшее помечай «устарело».
> Секреты (URL вебхука, токены, пароли) сюда не пиши. Пиши кратко, по-русски.
> Подробные правила — в [`AGENTS.md`](AGENTS.md).

---

## О проекте

- **Задача:** автоматически публиковать в Discord-канал бесплатные игры **Steam**
  (временные раздачи free-to-keep) и **Epic Games Store** (недельные и иные раздачи).
- **Без своего сервера:** опрос по расписанию выполняет **GitHub Actions**, отправка —
  через **Discord Webhook** (ни бота, ни токена бота не нужно).
- **Локальная папка:** `D:\проекты\discord`
- **Репозиторий (приватный):** <https://github.com/zussuzgc-web/discord-free-games>
  (аккаунт GitHub `zussuzgc-web`; на этом ПК `gh` CLI уже авторизован, git настроен).
- **Часовой пояс пользователя/машины:** Moscow, UTC+3 (`Russian Standard Time`).
- **Язык сообщений в канале и документации:** русский.

## Архитектура и файлы

| Файл | Назначение |
|---|---|
| `free_games.py` | основной скрипт: источники → дедупликация → embed → вебхук |
| `state.json` | `last_run` + уже отправленные раздачи; коммитится workflow после каждого запуска |
| `.github/workflows/free-games.yml` | расписание, установка зависимостей, запуск, коммит `state.json` |
| `requirements.txt` | `navig-games==0.11.2`, `requests`, `tzdata` |
| `tests/test_free_games.py` | 23 юнит-теста без сети и Discord (`unittest`) |
| `README.md` | описание для человека, ссылки, инструкции |
| `AGENTS.md` / `CLAUDE.md` / `.github/copilot-instructions.md` | правила для ИИ-агентов |
| `NOTES.md` | этот файл — общая база знаний |

Поток данных: `navig_games.engine.sources.epic` + `...steam` → `Offer` (dataclass) →
`select_new()` (сверка со `state.json`) → `build_embed()` → `post_embed()` (Discord) →
`save_state()` после каждой успешной отправки.

## Расписание и запуск

- Cron в workflow (с 2026-12-22): `"17 * * * *"` (UTC) = **каждый час в :17** (по Москве тоже :17).
  Проверка чаще, а сообщения всё равно только о новых играх (дедуп в `state.json`).
- ~~Cron `"0 3,9,15,21 * * *"` (UTC) = 00:00, 06:00, 12:00, 18:00 МСК — устарело~~:
  в начале часа GitHub задерживает и теряет плановые запуски (см. «Грабли»).
- GitHub cron всегда в UTC; задержки плановых запусков неизбежны, но при ежечасном
  опросе пропущенный слот догоняется следующим запуском (выборка идёт по «бесплатно сейчас»).
- Ручной запуск: вкладка Actions → «Run workflow», либо
  `gh workflow run free-games.yml -R zussuzgc-web/discord-free-games`.
- Логи запуска: `gh run view <run_id> -R zussuzgc-web/discord-free-games --log`.
- Страница запусков: <https://github.com/zussuzgc-web/discord-free-games/actions/workflows/free-games.yml>

## Секреты и доступы

- `DISCORD_WEBHOOK_URL` хранится в **GitHub Secrets** репозитория (не в коде).
- Обновить секрет: <https://github.com/zussuzgc-web/discord-free-games/settings/secrets/actions>
  → `DISCORD_WEBHOOK_URL` → Update, либо
  `gh secret set DISCORD_WEBHOOK_URL -R zussuzgc-web/discord-free-games`.
- Где взять URL вебхука: Discord → шестерёнка у канала → Интеграции → Вебхуки →
  Новый вебхук → «Копировать URL вебхука».
- Вебхук даёт **только отправку в один конкретный канал**; нужны права «Управление вебхуками».
- ⚠️ Вебхук был отправлен в чат при настройке — при желании пересоздать его в Discord
  и обновить секрет (код менять не нужно).
- В репозиторий и в заметки URL вебхука не записывать.

## navig-games: что это и как использовать в других проектах

- PyPI-пакет `navig-games` (на момент написания `0.11.2`, лицензия Apache-2.0,
  исходники: <https://github.com/navig-run/plugins/tree/main/navig-games>).
  Часть платформы [navig.run](https://navig.run), но **работает самостоятельно**
  (`pip install navig-games` → CLI `navig-games`), без демона navig.
- Что умеет: находит бесплатные игры (Epic, Steam free-to-keep, GOG/itch и др. через
  GamerPower), автоматически забирает бесплатное в Epic через браузер, ведёт
  библиотеку/скидки/расписание. Нам нужна только **функция поиска** — как библиотека.
- **Зависимости тяжёлые** (`navig-sdk`, `navig-vault`, `navig-browser[drive]` → playwright,
  cryptography и др.), холодная установка ~2–3 минуты. В Actions включён `cache: pip`.
- Импорт, который используем (без побочных эффектов, нужен только `requests`):

  ```python
  from navig_games.engine.sources import epic, steam

  data = epic.fetch_free_games(country="US", locale="en-US")
  # data == {"current": [FreeGame, ...], "upcoming": [FreeGame, ...]}
  # Никогда не бросает исключение: при сбое основного API уходит в fallback и может вернуть [].

  games = steam.free_to_keep(cc="us", use_cache=False, raise_on_error=True)
  # [FreeGame, ...] — только реальные раздачи (платная игра со скидкой 100%);
  # постоянно бесплатные (is_free=True) отбрасываются; raise_on_error=True — чтобы отличить сбой от «пусто».
  ```

- `FreeGame` (датакласс из `navig_games.engine.models`): `store`, `title`, `offer_id`,
  `slug` (у Steam = appid), `url`, `image`, `description`, `original_price` (строка,
  у Epic бывает `"0"`), `starts_at`, `ends_at` (ISO UTC), `is_current`;
  свойства `key` (`epic:<offer_id>` / `steam:<appid>`), `to_dict()`.
- **Важно:** у Steam `free_to_keep()` поле `ends_at` пустое — срок берём сами со страницы игры (см. ниже).
- `runner.check(store=...)` дополнительно подмешивает `giveaways` (GamerPower: itch, GOG и т.п.) —
  для «только Steam и Epic» вызываем источники напрямую или `runner.check("epic")` + `runner.check("steam")`.
- `Ledger`, `notify`, `schedule` рассчитаны на navig/файлы в домашней папке — в этом проекте не используются.
- CLI для ручной проверки: `navig-games check --json`, `navig-games check --store steam`.

## Источники и API: детали и грабли

### Epic Games Store

- API: `https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions?locale=en-US&country=US&allowCountries=US`
  (без авторизации). Берём элементы, где активен `promotions.promotionalOffers` и
  `price.totalPrice.discountPrice == 0`.
- У Epic бывают короткие «mystery»-раздачи на 1 день и обычные недельные (7 дней);
  `starts_at`/`ends_at` приходят в UTC.
- Картинка `OfferImageWide` — баннер 2560×1440 (имя файла бывает обманчивым, например
  `...-185x7.png`, но это нормальный широкий баннер).
- `description` у Epic иногда совпадает с названием или пустая — тогда не показываем.
- Цены при `country=US` — в USD.

### Steam

- Поиск раздач: `https://store.steampowered.com/search/results/?force_infinite=1&maxprice=free&specials=1&l=english&json=1`
  — в JSON **нет appid** (достаётся из пути картинки `/apps/<id>/`), а кандидаты бывают
  «мусорными» (не 100% скидка, DLC с `is_free=true`), поэтому каждый проверяется через
  `https://store.steampowered.com/api/appdetails?appids=<id>&cc=us&filters=basic,price_overview`.
- **Срок окончания free-to-keep** в API нет. Он есть в HTML страницы
  `https://store.steampowered.com/app/<appid>/?cc=us&l=english` (Cookie для возрастного
  гейта: `birthtime=283993201; wants_mature_content=1; lastagecheckage=1-0-1980`):
  - основной путь: `&quot;free_to_keep_ends&quot;:1799085600` — epoch в UTC, регулярка
    `free_to_keep_ends(?:&quot;|")\s*:\s*(\d+)`;
  - запасной путь: текст `Free to keep when you get it before Jan 4, 2027 @ 10:00am.` —
    время тихоокеанское (`America/Los_Angeles`), регулярка в `free_games.py`.
  - Проверено 2026-12-21 на appid `222621` → `2027-01-04 18:00 UTC`.
- На 2026-12-21 `free_to_keep()` возвращал 0 игр (Steam-раздач не было), Epic — 1 игру.

## Discord Webhook: переиспользуемо

- Отправка: `POST <webhook_url>?wait=true` с JSON
  `{"username": "...", "embeds": [{...}], "allowed_mentions": {"parse": []}}`.
  `allowed_mentions: {"parse": []}` гарантирует, что сообщение никого не пингует.
- Ответы: `200`/`204` — успех; `429` — подождать `retry_after` из тела (или `Retry-After`);
  `5xx`/сетевые ошибки — ретрай с паузой; `4xx` (например `401`) — не ретраить, сразу ошибка.
- Embed: `author`, `title` + `url` (заголовок-ссылка), `description` (сокращаем до 400),
  `fields` (`inline`), `image` (большая обложка), `footer`, `timestamp`, `color` (int).
  Лимиты Discord: title 256, description 4096, field.value 1024, до 10 embed в сообщении.
- **Разметка времени:** `<t:UNIX:f>` — полная дата/время в поясе и локали читателя;
  `<t:UNIX:R>` — относительное («через 5 дней»), обновляется само. Идеально для дедлайнов.
- Цвета магазинов в проекте: Epic `0x0074E4`, Steam `0x66C0F4`.
- Одно сообщение = одна карточка (одна игра): при сбое на середине уже отправленное
  зафиксировано в `state.json` и не продублируется.

## Дедупликация и `state.json`

```json
{
  "last_run": "2026-12-21T17:11:18+00:00",
  "sent": {
    "epic:74af9838712c44f7a8c3fd70a42b8acb": {
      "title": "Demonic Mahjong",
      "store": "epic",
      "sent_at": "2026-12-21T17:11:18+00:00",
      "ends_at": "2026-12-22T16:00:00+00:00"
    }
  }
}
```

- Ключи — `FreeGame.key` из navig-games (`epic:<offer_id>`, `steam:<appid>`).
- Если тот же ключ пришёл с **другой датой окончания** (разница > 24 ч) — это новая
  раздача (Steam может снова раздавать ту же игру через год), публикуем снова.
- Просроченные (`ends_at <= now`) не отправляются. Сортировка: сначала с ближайшим окончанием.
- `last_run` обновляется при каждом запуске → workflow всегда коммитит `state.json` →
  в репозитории всегда есть активность (GitHub отключает `schedule` после 60 дней без активности).
- Битый/неожиданный `state.json` → ошибка и выход без отправки (лучше не отправить, чем заспамить всё заново).

## GitHub Actions: переиспользуемо

- Триггеры: `schedule` (cron в UTC) + `workflow_dispatch`.
- `permissions: contents: write` — чтобы workflow мог пушить `state.json`.
- `concurrency: {group: free-games, cancel-in-progress: false}` — без параллельных запусков.
- Коммит состояния: `git config user.name/email` бота → `git add state.json` →
  `git commit` → `git pull --rebase origin "${GITHUB_REF_NAME}"` → `git push` (шаг `if: always()`).
- Ускорение: `actions/setup-python@v5` с `cache: pip`, `cache-dependency-path: requirements.txt`.
- `gh` и `git` на Windows PowerShell часто пишут прогресс в stderr — это не ошибка,
  смотри на код возврата/`--json` вывод.
- Приватные репозитории GitHub: 2000 бесплатных минут Actions в месяц; один прогон
  этого workflow ~40–60 с (с кэшем pip).

## Команды

```powershell
# тесты (venv с установленными зависимостями)
python -m unittest discover -s tests -t .

# что было бы отправлено, без отправки (нужен установленный navig-games)
python free_games.py --dry-run

# реальная отправка локально
$env:DISCORD_WEBHOOK_URL = "https://discord.com/api/webhooks/..."; python free_games.py

# ручной запуск в облаке и просмотр логов
gh workflow run free-games.yml -R zussuzgc-web/discord-free-games
gh run list -R zussuzgc-web/discord-free-games --limit 5
gh run view <run_id> -R zussuzgc-web/discord-free-games --log

# обновить секрет
gh secret set DISCORD_WEBHOOK_URL -R zussuzgc-web/discord-free-games
```

## Грабли и принятые решения

- 2026-12-21 — «navig-games» искался как сайт/репозиторий; на деле это PyPI-пакет
  (`pip install navig-games`), а не отдельный сайт. Находить по PyPI JSON: `https://pypi.org/pypi/navig-games/json`.
- 2026-12-21 — решено не использовать встроенные уведомления navig-games
  (Telegram/десктоп через `navig.notify`): они требуют navig; Discord-вебхук проще и без сервера.
- 2026-12-21 — `navig-games` ставится целиком (~2–3 мин), хотя для импорта источников
  хватило бы `requests`; оставлена честная установка пакета + кэш pip в Actions.
- 2026-12-21 — для Steam срок раздачи приходится доставать со страницы игры
  (`free_to_keep_ends`), т.к. `steam.free_to_keep()` возвращает `ends_at=""`.
- 2026-12-21 — «каждые 6 часов с 0:00» трактуется как местное время пользователя (МСК),
  поэтому cron в UTC сдвинут на 3 часа: `0 3,9,15,21 * * *`.
- 2026-12-21 — первый запуск (workflow_dispatch) отправил в канал текущую раздачу Epic
  «Demonic Mahjong»; `state.json` создан первым коммитом бота.
- 2026-12-22 — «одну игру отправило и больше не отправляло»: две причины.
  1) Новых игр не было: Epic «Demonic Mahjong» (отправлена 21.12) была активна до
     16:00 UTC 22.12, Steam-раздач не было; новая игра Epic «Dungeon Clawler» появилась
     только в 16:00 UTC (19:00 МСК) 22.12 — до этого момента отправлять было нечего.
  2) GitHub `schedule` в `:00` ненадёжен: при cron `0 3,9,15,21 * * *` за сутки пришли
     только 2 запуска (02:34 и 09:55 UTC) вместо 4, с опозданием на часы; слот 15:00 UTC
     (18:00 МСК) после появления новой игры так и не запустился.
  Решение: cron сменён на `17 * * * *` (каждый час в :17, не в начале часа). Логи
  плановых запусков подтвердили, что скрипт отрабатывал успешно и писал «новых: 0».
- 2026-12-22 — проверка источников вживую: Epic отдаёт `Dungeon Clawler` (старт
  2026-12-22T16:00Z, конец 2026-12-23T16:00Z, 1 день), Steam — 0 free-to-keep.

## Журнал дополнений

- 2026-12-21 — создан файл `NOTES.md` и правила для ИИ-агентов (`AGENTS.md`,
  `CLAUDE.md`, `.github/copilot-instructions.md`) (OpenCode / DeepSeek V4.1 Flash).
- 2026-12-22 — разобрана жалоба «отправило одну игру и больше не отправляет»: новых
  игр не было + GitHub терял/задерживал cron в `:00`; расписание переведено на
  ежечасный опрос в `:17`, вручную отправлена новая игра Epic «Dungeon Clawler»
  (OpenCode / DeepSeek V4.1 Flash).
