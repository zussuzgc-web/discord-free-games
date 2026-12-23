# Бесплатные игры Steam и Epic → Discord

Бот без сервера: GitHub Actions запускает [`free_games.py`](free_games.py) (по внешнему
cron, вручную или по резервному расписанию GitHub), тот через пакет
[`navig-games`](https://pypi.org/project/navig-games/) находит игры, которые сейчас
раздают бесплатно в **Epic Games Store** и **Steam** (free-to-keep), и отправляет
новинки в канал Discord через **вебхук** — красивой embed-карточкой с обложкой,
старой ценой и сроком раздачи.

- Репозиторий: <https://github.com/zussuzgc-web/discord-free-games> (публичный)
- Запуски: <https://github.com/zussuzgc-web/discord-free-games/actions/workflows/free-games.yml>
- Секреты (вебхук): <https://github.com/zussuzgc-web/discord-free-games/settings/secrets/actions>

## Как это работает

1. `navig_games.engine.sources.epic.fetch_free_games()` — текущие бесплатные игры Epic
   (официальное API промо-акций Epic).
2. `navig_games.engine.sources.steam.free_to_keep()` — временно бесплатные игры Steam
   (обычная платная игра со скидкой 100 %). Срок окончания раздачи берётся со страницы
   игры в Steam (`free_to_keep_ends`), т.к. сам navig-games его не отдаёт.
3. `state.json` хранит уже отправленные раздачи (`ключ → дата окончания`), поэтому
   одна и та же игра не публикуется повторно. Если та же игра снова попадёт в раздачу
   с другой датой окончания (бывает в Steam), она уйдёт в канал ещё раз.
4. Каждая новая игра отправляется отдельным сообщением вебхука; `state.json`
   сохраняется после каждой успешной отправки и коммитится обратно в репозиторий.
5. Сообщение — embed-карточка:
   - автор/заголовок-ссылка: магазин и название игры;
   - обложка;
   - «🛒 Магазин», «💰 Цена» (`~~$19.99~~ → бесплатно` или просто «бесплатно»);
   - «⏳ Раздаётся»: для Epic — длительность акции + дата окончания, для Steam — дата
     окончания. Даты выводятся Discord-разметкой `<t:…:f>` / `<t:…:R>`, поэтому у
     каждого читателя показываются в его часовом поясе и на его языке, а «через N дней»
     обновляется само;
   - пингов нет (`allowed_mentions: {"parse": []}`), сообщения идут от имени
     «Бесплатные игры».

## Запуск и расписание

Проверка и отправка выполняются **на серверах GitHub** (GitHub Actions, workflow
[`free-games.yml`](.github/workflows/free-games.yml)). Запустить workflow можно так:

1. **Внешний cron — самый простой способ для автоматизации (рекомендуется):** бесплатный
   сервис [cron-job.org](https://cron-job.org/en/) раз в 30 минут вызывает GitHub API
   `workflow_dispatch`. Настройка — в разделе «Внешний cron» ниже.
2. **Вручную:** вкладка **Actions** → **Free games → Discord** → **Run workflow**
   (или `gh workflow run free-games.yml -R zussuzgc-web/discord-free-games`).
3. **Встроенный `schedule` GitHub** — `cron: "23 */2 * * *"` (каждые 2 часа в :23 UTC),
   оставлен только как резерв. Полагаться на него нельзя: GitHub сильно задерживает и
   теряет плановые запуски (2026-12-22: 2 запуска из 4 попыток; 2026-12-22/23: 3 запуска
   из 24, с опозданием на 4–13 часов).

### Внешний cron (cron-job.org) — самый простой способ

> **На 2026-12-23 задание уже настроено и работает:** cron-job.org, задание «123»
> (id 9147010), каждые 30 минут, Europe/Moscow; токен `discord-free-games-cron`
> (fine-grained, без срока, доступ только к `discord-free-games`, Actions: Read and write).
> Тестовый запуск — `204 No Content`. Инструкция ниже нужна, если пересоздаёшь задание
> или меняешь токен.

Нужны токен GitHub и задание в cron-job.org.

1. **Токен GitHub** (fine-grained PAT):
   <https://github.com/settings/personal-access-tokens/new>
   - Repository access: **Only select repositories** → `zussuzgc-web/discord-free-games`
     (либо **Public repositories** — репозиторий публичный);
   - Permissions → Repository permissions → **Actions: Read and write** — обязательно
     (Metadata: Read-only подтянется само);
   - Generate token → скопировать `github_pat_…` (показывается один раз).
   - ⚠️ Проверено 2026-12-23: правка прав уже существующего fine-grained PAT
     (Edit → Actions: Read and write) может не сработать — API продолжает отвечать `403`.
     Если после правки всё ещё 403 — **создай новый токен** (или Regenerate) с нужными
     правами и замени его в cron-job.org.
   - Если GitHub отвечает **403** `Resource not accessible by personal access token` —
     у токена нет права Actions: Read and write; если **404** — токен не видит репозиторий.

2. **Задание в cron-job.org:** регистрация — <https://console.cron-job.org/signup>
   (бесплатно), затем **Create cronjob**:
   - URL:
     `https://api.github.com/repos/zussuzgc-web/discord-free-games/actions/workflows/free-games.yml/dispatches`
   - Schedule: каждые 30 минут (или свой cron, например `*/30 * * * *`), часовой пояс — Москва;
   - Advanced → Request method: **POST**;
   - Headers (добавить по одному):
     - `Authorization: Bearer github_pat_…`
     - `Accept: application/vnd.github+json`
     - `X-GitHub-Api-Version: 2022-11-28`
   - Request body: `{"ref":"main"}`, тип содержимого — `application/json`;
   - Быстрее всего: кнопка **Import from cURL** → вставить одну команду, и cron-job.org сам
     заполнит URL, метод, заголовки и тело:

     ```bash
     curl -X POST "https://api.github.com/repos/zussuzgc-web/discord-free-games/actions/workflows/free-games.yml/dispatches" \
       -H "Authorization: Bearer github_pat_…" \
       -H "Accept: application/vnd.github+json" \
       -H "X-GitHub-Api-Version: 2022-11-28" \
       -H "Content-Type: application/json" \
       -d '{"ref":"main"}'
     ```

   - **Тестовый запуск**: успех — это HTTP **204 No Content** (пустой ответ), а не ошибка.
     В репозитории появится новый запуск workflow.

Документация GitHub по этому запросу:
<https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event>.

Репозиторий публичный, поэтому минуты стандартных раннеров GitHub Actions бесплатны и не
ограничены (лимит 2000 минут в месяц действует только для приватных). `state.json` помнит
всё отправленное, в канал уходят только новые раздачи, поэтому частые проверки не создают
дублей. GitHub cron работает в UTC.

## Настройка

### Вебхук Discord

Секрет репозитория `DISCORD_WEBHOOK_URL` уже добавлен. Чтобы заменить его (например,
если пересоздали вебхук в Discord):

- веб-интерфейс: <https://github.com/zussuzgc-web/discord-free-games/settings/secrets/actions>
  → `DISCORD_WEBHOOK_URL` → **Update**;
- или из консоли: `gh secret set DISCORD_WEBHOOK_URL -R zussuzgc-web/discord-free-games`.

Где взять сам URL: Discord → шестерёнка у канала → Интеграции → Вебхуки → Новый вебхук →
«Копировать URL вебхука».

### Локальный запуск и тесты

```bash
pip install -r requirements.txt
python free_games.py --dry-run        # показать новые раздачи и карточки, ничего не отправляя
DISCORD_WEBHOOK_URL="https://discord.com/api/webhooks/..." python free_games.py   # реальная отправка
python -m unittest discover -s tests -t .     # тесты (без сети и без Discord)
```

На Windows для `set`/PowerShell: `$env:DISCORD_WEBHOOK_URL="..."; python free_games.py`.

## Файлы

| Файл | Назначение |
|---|---|
| `free_games.py` | поиск раздач, дедупликация, embed-карточки, отправка в вебхук |
| `state.json` | что уже отправлено + время последнего запуска (коммитится workflow) |
| `.github/workflows/free-games.yml` | расписание, установка зависимостей, запуск, коммит `state.json` |
| `requirements.txt` | `navig-games==0.11.2`, `requests`, `tzdata` |
| `tests/test_free_games.py` | тесты: разбор дат Steam, длительности, embed, состояние, вебхук |
| `NOTES.md` | база знаний проекта (в т.ч. переиспользуемые заметки про navig-games, Steam/Epic API, вебхук, Actions) |
| `AGENTS.md`, `CLAUDE.md`, `.github/copilot-instructions.md` | правило для ИИ-агентов: читать и дополнять `NOTES.md` |

## Ограничения и заметки

- Только **Steam free-to-keep** и **Epic**; постоянные free-to-play игры и DLC-наборы,
  которые navig-games не считает раздачами, не публикуются.
- Epic отдаёт цены в USD (регион `US`), поэтому старая цена у Epic может быть в долларах;
  у Steam — в той валюте, которую вернул Steam для региона `us`.
- Steam-раздача может не иметь даты окончания, если страница игры её не содержит —
  тогда в карточке пишется «срок не указан — успейте забрать».
- GitHub отключает `schedule` после 60 дней без активности в репозитории, но workflow
  коммитит `state.json` (`last_run`) при каждом запуске, так что активность есть всегда.
- `workflow_dispatch` и `schedule` идут с `concurrency: free-games`, два запуска
  одновременно не выполняются.
- Внешний cron (cron-job.org) хранит GitHub-токен у себя; токену нужно только право
  Actions: Read and write (Metadata: Read-only подтягивается само). В репозиторий он не
  попадает; токен, попавший в переписку или логи, лучше пересоздать.
