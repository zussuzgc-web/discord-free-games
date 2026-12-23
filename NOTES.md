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
- **Репозиторий (публичный с 2026-12-23):** <https://github.com/zussuzgc-web/discord-free-games>
  (аккаунт GitHub `zussuzgc-web`; на этом ПК `gh` CLI уже авторизован, git настроен).
  Создан был приватным; сделан публичным, чтобы заработал уже созданный пользователем
  fine-grained PAT с доступом «Public repositories» и чтобы не было лимита минут Actions.
  Секретов в коде/истории нет (вебхук — в GitHub Secrets; проверено поиском по `git log -p`).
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

- **Текущая схема (с 2026-12-23, после удаления локального диспетчера):**
  1. **Основной способ — внешний cron (cron-job.org), настроен и работает с 2026-12-23:**
     задание «123» (id 9147010, <https://console.cron-job.org/jobs/9147010>), каждые
     30 минут, Europe/Moscow, `POST` + 4 заголовка + тело `{"ref":"main"}`, токен
     `discord-free-games-cron`. Проверено кнопкой «Тестовый запуск» → `204 No Content`.
     Не зависит от ПК; рецепт и грабли — ниже.
  2. **Резерв: облачный `schedule`** — в workflow `cron: "23 */2 * * *"` (UTC), каждые
     2 часа в :23. Оставлен как есть; полагаться на него нельзя (см. ниже).
- ~~Бюджет минут приватного репо — 2000/мес: внешний cron раз в 30 мин (48 запусков/сутки,
  по ~1 минуте: billing округляет каждый запуск вверх) + резерв `schedule` (до 12/сутки)
  = максимум ~1860 мин/мес~~ — устарело: с 2026-12-23 репозиторий публичный, минуты
  стандартных раннеров GitHub Actions бесплатны и не ограничены. Если снова сделать
  приватным — вернуться к лимиту 2000 мин/мес и этой арифметике.
- ~~Локальный диспетчер (Планировщик задач Windows)~~ — устарело/удалено 2026-12-23 по
  просьбе пользователя: задача `FreeGamesDiscord-Dispatch` снята
  (`Unregister-ScheduledTask -TaskName FreeGamesDiscord-Dispatch`), файлы
  `scripts/dispatch.ps1`, `scripts/register-task.ps1` и папка `.local/` удалены.
  Идея была: каждые 30 минут `gh workflow run` с ПК (работало только при включённом ПК
  и вошедшем пользователе). Пользователь выбрал облачную автоматизацию (п. 1).
- ~~Cron `"17 * * * *"` (UTC) — каждый час в :17~~ — устарело (2026-12-22/23): пришло
  3 запуска из 24 за сутки (в 23:04, 03:19, 11:28 UTC), опоздания на часы; не помогло.
- ~~Cron `"0 3,9,15,21 * * *"` (UTC) = 00:00, 06:00, 12:00, 18:00 МСК~~ — устарело (2026-12-22):
  пришло 2 запуска из 4, вечерний слот после выхода игры не пришёл.
- GitHub cron всегда в UTC. Полностью полагаться на `schedule` в этом репозитории нельзя
  (см. «Грабли»); пропущенный запуск догоняется следующим, выборка идёт по «бесплатно сейчас».
- Ручной запуск: вкладка Actions → «Run workflow», либо
  `gh workflow run free-games.yml -R zussuzgc-web/discord-free-games`.
- Логи запуска: `gh run view <run_id> -R zussuzgc-web/discord-free-games --log`.
- Страница запусков: <https://github.com/zussuzgc-web/discord-free-games/actions/workflows/free-games.yml>

## Внешний cron (cron-job.org): рецепт для workflow_dispatch

- Сервис: <https://cron-job.org/en/>, регистрация — <https://console.cron-job.org/signup>
  (бесплатно; умеет кастомные метод/заголовки/тело, тестовый запуск, уведомления о сбоях).
- Токен (с 2026-12-23): fine-grained PAT **`discord-free-games-cron`** (создан под
  `zussuzgc-web`; Repository access: Only select repositories → `zussuzgc-web/discord-free-games`;
  Permissions: Actions — Read and write, Metadata — Read-only; No expiration). Создаётся на
  <https://github.com/settings/personal-access-tokens/new>. Значение токена хранится только
  в заголовке `Authorization` задания cron-job.org (в репозиторий/заметки не пишется).
  Прежний токен `discordopencode` (светился в чате, права не применились) удалён 2026-12-23.
  По документации GitHub для `Create a workflow dispatch event` нужен ровно один permission —
  «Actions» repository permissions (write); Contents не нужен.
- ⚠️ Правка прав уже созданного fine-grained PAT (Edit → Actions: Read and write) в проверке
  2026-12-23 **не подействовала**: API продолжал отвечать 403 спустя несколько минут (и
  rerun, и dispatch). Помогло только создание **нового** токена. Если правишь существующий
  и всё ещё 403 — создавай новый (или Regenerate).
- Задание cron-job.org (с 2026-12-23): «123», id 9147010; расписание «Каждые 30 минут»,
  Europe/Moscow, включено. Заполнено через **Import from cURL** одной командой (URL, POST,
  4 заголовка, тело) — до этого задание было без заголовков/тела и не работало.
  «Тестовый запуск» → `204 No Content` (~1.2 с).
- Диагностика ответов GitHub API: **403** `Resource not accessible by personal access
  token` → у токена нет Actions: Read and write; **404 Not Found** на существующий репо →
  токен его не видит (для приватного репо: доступ «Public repositories» или репо не выбран
  в Only select repositories); **204 No Content** → успех.
- Запрос: `POST https://api.github.com/repos/zussuzgc-web/discord-free-games/actions/workflows/free-games.yml/dispatches`
  - headers: `Authorization: Bearer github_pat_…`, `Accept: application/vnd.github+json`,
    `X-GitHub-Api-Version: 2022-11-28`, `Content-Type: application/json`;
  - body: `{"ref":"main"}`;
  - успех = HTTP **204 No Content** (пустое тело), не 200.
  Документация: <https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event>.
- Расписание в cron-job.org: каждые 30 минут (`*/30 * * * *`), часовой пояс Москва.
- Альтернативы: любой внешний cron (EasyCron и т.п.), serverless со своим cron
  (Cloudflare Workers), VPS с системным cron — логика та же: вызвать `workflow_dispatch`;
  секрет вебхука остаётся в GitHub Secrets.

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
- Токен внешнего cron (fine-grained PAT `discord-free-games-cron`) хранится только в
  заголовке задания cron-job.org; в репозиторий и заметки не записывается.
- Управление токенами: <https://github.com/settings/personal-access-tokens> (на 2026-12-23
  там `discord-free-games-cron` и `opencode`; `discordopencode` удалён).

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
- Публичные репозитории GitHub (текущий случай): стандартные раннеры Actions бесплатны
  без лимита минут. Приватные: 2000 бесплатных минут в месяц. Один прогон этого workflow
  ~30–40 с (с кэшем pip), но billing округляет каждый запуск вверх до 1 минуты.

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
- 2026-12-23 — снова «не отправляется»: причина та же связка — (а) новая игра Epic
  `Fortune Seller` появилась в 16:00 UTC (19:00 МСК, 1 день, до 2026-12-24T16:00Z);
  (б) GitHub `schedule` при `17 * * * *` за сутки дал только 3 запуска (23:04, 03:19,
  11:28 UTC) — после 11:28 UTC запусков не было, поэтому новая игра не ушла.
  Логи всех запусков — `новых: 0` (до 16:00 UTC новинок не было); код и вебхук исправны.
  Вывод: **на GitHub `schedule` в этом репозитории полагаться нельзя** — смена частоты
  и минуты (`:00` → `:17` → каждый час) throughput не подняла (всё те же ~3 запуска/сутки,
  опоздания 4–13 ч). GitHub status при этом «operational».
- 2026-12-23 — решение: основной контур — локальный Планировщик задач Windows
  (`scripts/dispatch.ps1` + `register-task.ps1`, каждые 30 минут дергает
  `workflow_dispatch` через уже авторизованный `gh`), облачный `schedule` — резерв
  каждые 2 часа (`23 */2 * * *`). Бюджет минут: максимум 60 запусков/сутки ≈ 1860 мин/мес
  при лимите 2000. `gh run` вручную 2026-12-23 16:55Z отправил `Fortune Seller`.
- 2026-12-23 — грабля кодировки: `.ps1`-скрипты держать **ASCII-only** — Windows
  PowerShell 5.1 читает UTF-8 без BOM как ANSI, кириллица в комментариях/строках ломается.
  Кириллический путь `D:\проекты\discord\...` в аргументах задачи Планировщика работает
  (XML задачи в Unicode), в консольном выводе `Register-ScheduledTask` может выглядеть
  кракозябрами — не ошибка.
- 2026-12-23 — `New-ScheduledTaskTrigger -Once ... -RepetitionInterval PT30M` без
  `-RepetitionDuration` даёт бессрочное повторение (в XML нет `<Duration>`); проверять
  надо `NextRunTime`, а не флаг `StopAtDurationEnd`.
- 2026-12-23 — пользователь уточнил, что всё должно работать в облаке (на серверах GitHub),
  без зависимости от его ПК. Локальный диспетчер (задача Планировщика + `scripts/*.ps1` +
  `.local/`) удалён. Выбран самый простой облачный способ: внешний cron **cron-job.org**
  → GitHub API `workflow_dispatch` (нужен fine-grained PAT с Actions: Read and write на
  этот репозиторий). Пока пользователь не завёл аккаунт/токен, автоматика = ручной запуск
  и ненадёжный резервный `schedule`.
- 2026-12-23 — GitHub API `workflow_dispatch` отвечает **204 No Content** при успехе
  (это сбивает с толку в тестах cron-job.org — пустой ответ = успех, не ошибка).
- 2026-12-23 — «cron-job.org не работает» + пользователь прислал свой fine-grained PAT.
  Диагностика через API: токен валиден и принадлежит `zussuzgc-web` (`GET /user` → 200),
  но `GET /repos/.../discord-free-games` → **404**, пока репо было приватным, а
  `GET /user/repos` показывал только 5 публичных репо → токен создан с доступом
  «Public repositories» (дефолт), приватный репо в него не входил. После перевода репо
  в публичный (`gh repo edit ... --visibility public --accept-visibility-change-consequences`):
  repo/workflow → 200, а `POST .../dispatches` → **403** `Resource not accessible by
  personal access token` → у токена нет Actions: Read and write. Итог: токену нужны
  оба условия — видеть репо и иметь Actions: write. Токен светился в чате — после
  настройки его стоит пересоздать (edit permissions: https://github.com/settings/personal-access-tokens).
- 2026-12-23 — репозиторий переведён в **публичный**: кода/секретов в нём нет (вебхук в
  GitHub Secrets, в истории только плейсхолдеры), зато существующий токен с доступом
  «Public repositories» видит репо, а минуты Actions стали без лимита. Откат:
  `gh repo edit zussuzgc-web/discord-free-games --visibility private --accept-visibility-change-consequences`.
- 2026-12-23 — «сделай сам через браузер»: работал через **browse** (реальный Chromium
  пользователя, расширение; сначала `paired-offline` → через несколько секунд `connected`,
  `tools.browse.status()`), вкладка пользователя была `lent` — при закрытии возвращается
  пользователю (`released`), а не закрывается. In-app browser (`tools.browser`) — отдельный
  профиль, в GitHub не залогинен (бесполезен для правок без входа). Правку токена в UI
  сделали в browse, а не в in-app.
- 2026-12-23 — при редактировании fine-grained PAT в UI: чтобы появилась вкладка
  «Repositories» в Permissions, надо сначала выбрать **Only select repositories** и выбрать
  репозиторий (при «Public repositories» показывается только вкладка Account). В пикере
  «Add permissions» список перерисовывается: клик по ref может попасть в соседний пункт
  (так случайно добавился Administration) — надёжнее вбить имя права в Search и кликать
  единственный пункт. Новый токен создаётся в два шага: «Generate token» → подтверждение
  в диалоге «New personal access token» → затем значение в `#new-access-token` (одноразовый
  показ, читается из `input#new-access-token.value`).
- 2026-12-23 — задание cron-job.org у пользователя уже было («123», каждые 30 минут), но
  без заголовков/тела (обычный GET) — поэтому «cron-job.org не работает». Починили:
  «Расширенное» → «Import from cURL» с полной curl-командой → Import подставил URL, метод
  POST, 4 заголовка и тело `{"ref":"main"}`; «Сохранить»; «Тестовый запуск» → 204.
  У cron-job.org «Тестовый запуск» подтверждается диалогом (кнопка может выглядеть
  disabled в snap, пока не готов Turnstile — подождать и кликнуть по ref).

## Журнал дополнений

- 2026-12-21 — создан файл `NOTES.md` и правила для ИИ-агентов (`AGENTS.md`,
  `CLAUDE.md`, `.github/copilot-instructions.md`) (OpenCode / DeepSeek V4.1 Flash).
- 2026-12-22 — разобрана жалоба «отправило одну игру и больше не отправляет»: новых
  игр не было + GitHub терял/задерживал cron в `:00`; расписание переведено на
  ежечасный опрос в `:17`, вручную отправлена новая игра Epic «Dungeon Clawler»
  (OpenCode / DeepSeek V4.1 Flash).
- 2026-12-23 — та же жалоба снова: `Fortune Seller` (Epic, 19:00 МСК) не ушла, т.к.
  GitHub `schedule` дал 3 запуска за сутки. Добавлен локальный диспетчер
  (Планировщик задач Windows, каждые 30 минут → `workflow_dispatch`), облачный cron
  переведён в резерв `23 */2 * * *`; вручную отправлен `Fortune Seller`; скрипты
  `scripts/dispatch.ps1`, `scripts/register-task.ps1`; задача зарегистрирована и
  проверена (OpenCode / DeepSeek V4.1 Flash).
- 2026-12-23 — по просьбе пользователя локальный диспетчер удалён (задача снята, скрипты
  и `.local/` удалены), в README/NOTES добавлена пошаговая инструкция «Внешний cron
  (cron-job.org) → workflow_dispatch» как самый простой облачный способ автоматизации
  (OpenCode / DeepSeek V4.1 Flash).
- 2026-12-23 — разобрана причина «cron-job.org не работает»: присланный fine-grained PAT
  не видел приватный репо (404), а после публикации репо — не имел Actions: write (403).
  Репозиторий сделан публичным, в README/NOTES добавлена диагностика 403/404 и требование
  Actions: Read and write; пользователю рекомендовано поправить токен и пересоздать его
  (OpenCode / DeepSeek V4.1 Flash).
- 2026-12-23 — доведено до работы через браузер пользователя (browse): правка старого
  токена не помогла (403 оставался), создан новый fine-grained PAT `discord-free-games-cron`
  (1 репо, Actions RW, без срока) → dispatch 204; старый `discordopencode` удалён.
  В cron-job.org (аккаунт пользователя был залогинен) задание «123» (id 9147010) дополнено
  через Import from cURL: POST, 4 заголовка, тело `{"ref":"main"}`; «Тестовый запуск» →
  204 No Content, workflow-run успешен. Вкладки агента закрыты/возвращены
  (OpenCode / DeepSeek V4.1 Flash).
