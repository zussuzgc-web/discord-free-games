# Бесплатные игры Steam и Epic → Discord

Бот без сервера: GitHub Actions каждые 6 часов (00:00, 06:00, 12:00, 18:00 по Москве)
запускает [`free_games.py`](free_games.py), тот через пакет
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

## Расписание

В [`.github/workflows/free-games.yml`](.github/workflows/free-games.yml):

```yaml
on:
  schedule:
    - cron: "0 3,9,15,21 * * *"   # 00:00, 06:00, 12:00, 18:00 МСК
```

GitHub cron работает в **UTC**, поэтому для Москвы (UTC+3) это 03:00, 09:00, 15:00 и
21:00 UTC. Для другого часового пояса сдвиньте часы: `UTC = местное время − смещение`.

Важно: плановые запуски GitHub Actions могут задерживаться на несколько минут (иногда
до десятков минут) при высокой нагрузке — это нормально, игры всё равно будут
опубликованы. Пропущенный слот догоняется следующим запуском: `state.json` помнит всё
отправленное, а выборка идёт по играм, которые бесплатны прямо сейчас.

Ручной запуск: вкладка **Actions** → **Free games → Discord** → **Run workflow**
(или `gh workflow run free-games.yml -R zussuzgc-web/discord-free-games`).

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
