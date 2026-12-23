# Бесплатные игры Steam и Epic → Discord

Бот без сервера: GitHub Actions запускает [`free_games.py`](free_games.py) (каждые
30 минут по триггеру с ПК + резервные облачные запуски), тот через пакет
[`navig-games`](https://pypi.org/project/navig-games/) находит игры, которые сейчас
раздают бесплатно в **Epic Games Store** и **Steam** (free-to-keep), и отправляет
новинки в канал Discord через **вебхук** — красивой embed-карточкой с обложкой,
старой ценой и сроком раздачи.

- Репозиторий: <https://github.com/zussuzgc-web/discord-free-games> (приватный)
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

Запуск устроен в два слоя, чтобы новая игра попадала в канал вскоре после появления:

1. **Основной — локальный диспетчер (Планировщик задач Windows).** Задача
   `FreeGamesDiscord-Dispatch` каждые **30 минут** запускает
   [`scripts/dispatch.ps1`](scripts/dispatch.ps1): тот вызывает
   `gh workflow run free-games.yml`, то есть ставит облачный запуск `workflow_dispatch`.
   Работает, пока пользователь вошёл в Windows (в том числе когда экран заблокирован);
   после сна/выключения догоняет пропущенный запуск (`StartWhenAvailable`). Если ПК был
   выключен, когда игра появилась, уведомление уйдёт в течение ~30 минут после включения.
   Лог: `.local\dispatch.log` (не коммитится).

   ```powershell
   # проверить
   Get-ScheduledTask -TaskName FreeGamesDiscord-Dispatch | Get-ScheduledTaskInfo
   # пересоздать на другом ПК (нужен gh auth login)
   powershell -ExecutionPolicy Bypass -File scripts\register-task.ps1
   # удалить
   Unregister-ScheduledTask -TaskName FreeGamesDiscord-Dispatch
   ```

2. **Резервный — облачный `schedule` в GitHub Actions.** В
   [`.github/workflows/free-games.yml`](.github/workflows/free-games.yml) оставлен
   `cron: "23 */2 * * *"` — попытка каждые 2 часа в :23 UTC, на случай когда ПК выключен.

**Почему не полагаться только на GitHub `schedule`:** GitHub сильно задерживает и теряет
плановые запуски. Факты: 2026-12-22 при `0 3,9,15,21 * * *` пришло 2 запуска из 4 (с
опозданием на часы), вечерний слот после выхода новой игры не пришёл вовсе; 2026-12-22/23
при `17 * * * *` пришло 3 запуска из 24 (интервалы 4–13 часов). Поэтому основной контур —
локальный диспетчер, а не расписание GitHub.

`state.json` помнит всё отправленное, в канал уходят только новые раздачи, поэтому частые
проверки не создают дублей. Лимит бесплатных минут приватного репозитория — 2000 в месяц:
даже в идеале 48 локальных + 12 облачных запусков в сутки (по ~1 минуте) дают максимум
~1860 минут — укладываемся. GitHub cron работает в UTC.

Ручной запуск: вкладка **Actions** → **Free games → Discord** → **Run workflow**
(или `gh workflow run free-games.yml -R zussuzgc-web/discord-free-games`).

Если ПК часто выключен и нужны уведомления 24/7 без него — нужен внешний cron
(например, cron-job.org), дергающий `workflow_dispatch` через GitHub API с токеном,
либо serverless-платформа со своим cron (Cloudflare Workers и т.п.). Текущая схема
работает без дополнительных аккаунтов.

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
| `scripts/dispatch.ps1` | локальный триггер `workflow_dispatch` (вызывается Планировщиком задач) |
| `scripts/register-task.ps1` | создаёт/обновляет задачу `FreeGamesDiscord-Dispatch` (каждые 30 минут) |
| `.local/dispatch.log` | лог локального триггера (в `.gitignore`) |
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
- Локальный диспетчер использует вход `gh` CLI текущего пользователя (`gh auth status`);
  токен лежит в диспетчере учётных данных Windows и в репозиторий не попадает. Задача
  работает, только пока пользователь вошёл в Windows; когда ПК выключен — остаётся
  облачный резерв `schedule`.
