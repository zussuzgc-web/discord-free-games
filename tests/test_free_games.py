"""Тесты для free_games.py (без сети и без реального Discord)."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import free_games as fg

UTC = timezone.utc
NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)


def epic_offer(**overrides) -> fg.Offer:
    data = dict(
        key="epic:abc123",
        store="epic",
        title="Demonic Mahjong",
        url="https://store.epicgames.com/en-US/p/demonic-mahjong-b2778d",
        image="https://cdn1.epicgames.com/wide.png",
        description="Demonic Mahjong",
        original_price="0",
        starts_at=datetime(2026, 12, 18, 16, 0, tzinfo=UTC),
        ends_at=datetime(2026, 12, 25, 16, 0, tzinfo=UTC),
    )
    data.update(overrides)
    return fg.Offer(**data)


def steam_offer(**overrides) -> fg.Offer:
    data = dict(
        key="steam:222621",
        store="steam",
        title="The Holiday Express",
        url="https://store.steampowered.com/app/222621/",
        image="https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/222621/header.jpg",
        original_price="$29.99",
        starts_at=None,
        ends_at=datetime(2027, 1, 4, 18, 0, tzinfo=UTC),
    )
    data.update(overrides)
    return fg.Offer(**data)


class ParseTests(unittest.TestCase):
    def test_parse_iso_variants(self):
        self.assertEqual(fg.parse_iso("2026-12-22T16:00:00.000Z"), datetime(2026, 12, 22, 16, tzinfo=UTC))
        self.assertEqual(fg.parse_iso("2026-12-22T16:00:00+00:00"), datetime(2026, 12, 22, 16, tzinfo=UTC))
        self.assertIsNone(fg.parse_iso(""))
        self.assertIsNone(fg.parse_iso(None))
        self.assertIsNone(fg.parse_iso("not a date"))

    def test_steam_ends_from_embedded_json(self):
        html = (
            '&quot;free_to_keep_ends&quot;:1799085600,&quot;free_to_keep_base_package&quot;:55820'
            '<p class="game_purchase_discount_quantity ">Free to keep when you get it before '
            "Jan 4, 2027 @ 10:00am.</p>"
        )
        self.assertEqual(fg.parse_steam_free_to_keep_ends(html), datetime(2027, 1, 4, 18, 0, tzinfo=UTC))

    def test_steam_ends_falls_back_to_text(self):
        html = (
            '<p class="game_purchase_discount_quantity ">Free to keep when you get it before '
            "Jan 4, 2027 @ 10:00am.\t\t\tSome limitations apply.</p>"
        )
        self.assertEqual(fg.parse_steam_free_to_keep_ends(html), datetime(2027, 1, 4, 18, 0, tzinfo=UTC))

    def test_steam_text_summer_time_is_pacific(self):
        html = "Free to keep when you get it before Jul 4, 2027 @ 10:00am. Some limitations apply."
        self.assertEqual(fg.parse_steam_free_to_keep_ends(html), datetime(2027, 7, 4, 17, 0, tzinfo=UTC))

    def test_steam_ends_unknown(self):
        self.assertIsNone(fg.parse_steam_free_to_keep_ends("<html>ничего нет</html>"))
        self.assertIsNone(fg.parse_steam_free_to_keep_ends(""))


class FormatTests(unittest.TestCase):
    def test_human_duration(self):
        self.assertEqual(fg.human_duration(7 * 86400), "7 дней")
        self.assertEqual(fg.human_duration(86400), "1 день")
        self.assertEqual(fg.human_duration(2 * 86400), "2 дня")
        self.assertEqual(fg.human_duration(5 * 3600), "5 ч")
        self.assertEqual(fg.human_duration(3600 + 20 * 60), "1 ч")
        self.assertEqual(fg.human_duration(45 * 60), "45 мин")
        self.assertEqual(fg.human_duration(5), "меньше минуты")

    def test_clean_price(self):
        for raw in ("", "0", "0.00", "$0", "$0.00", "0 ₽", "Free", "бесплатно", "N/A"):
            self.assertEqual(fg.clean_price(raw), "", raw)
        self.assertEqual(fg.clean_price("$29.99"), "$29.99")
        self.assertEqual(fg.clean_price(" 19,99 € "), "19,99 €")

    def test_epic_embed(self):
        offer = epic_offer(description="A spooky tile-matching puzzle with demons.")
        embed = fg.build_embed(offer, NOW)
        ends = int(datetime(2026, 12, 25, 16, 0, tzinfo=UTC).timestamp())
        self.assertEqual(embed["author"]["name"], "Epic Games Store")
        self.assertEqual(embed["title"], "Demonic Mahjong")
        self.assertEqual(embed["url"], offer.url)
        self.assertEqual(embed["color"], fg.STORE_COLORS["epic"])
        self.assertEqual(embed["image"], {"url": offer.image})
        self.assertEqual(embed["description"], "A spooky tile-matching puzzle with demons.")
        fields = {f["name"]: f["value"] for f in embed["fields"]}
        self.assertEqual(fields["🛒 Магазин"], "Epic Games Store")
        self.assertEqual(fields["💰 Цена"], "**бесплатно**")  # original_price "0" не показываем
        self.assertEqual(fields["⏳ Раздаётся"], f"**7 дней** · до <t:{ends}:f> (<t:{ends}:R>)")
        self.assertEqual(embed["footer"]["text"], fg.EMBED_FOOTER)

    def test_epic_embed_keeps_description_only_when_it_adds_info(self):
        embed = fg.build_embed(epic_offer(description="Demonic Mahjong"), NOW)
        self.assertNotIn("description", embed)
        long_desc = "x" * 1000
        embed = fg.build_embed(epic_offer(description=long_desc), NOW)
        self.assertEqual(len(embed["description"]), fg.MAX_DESCRIPTION)
        self.assertTrue(embed["description"].endswith("…"))

    def test_epic_embed_with_old_price(self):
        embed = fg.build_embed(epic_offer(original_price="$19.99", starts_at=None), NOW)
        fields = {f["name"]: f["value"] for f in embed["fields"]}
        self.assertEqual(fields["💰 Цена"], "~~$19.99~~ → **бесплатно**")
        ends = int(datetime(2026, 12, 25, 16, 0, tzinfo=UTC).timestamp())
        self.assertEqual(fields["⏳ Раздаётся"], f"до <t:{ends}:f> (<t:{ends}:R>)")

    def test_steam_embed(self):
        offer = steam_offer()
        embed = fg.build_embed(offer, NOW)
        ends = int(datetime(2027, 1, 4, 18, 0, tzinfo=UTC).timestamp())
        self.assertEqual(embed["author"]["name"], "Steam")
        self.assertEqual(embed["color"], fg.STORE_COLORS["steam"])
        self.assertNotIn("description", embed)
        fields = {f["name"]: f["value"] for f in embed["fields"]}
        self.assertEqual(fields["💰 Цена"], "~~$29.99~~ → **бесплатно**")
        self.assertEqual(fields["⏳ Раздаётся"], f"до <t:{ends}:f> (<t:{ends}:R>)")

    def test_embed_without_end_date(self):
        embed = fg.build_embed(steam_offer(ends_at=None), NOW)
        fields = {f["name"]: f["value"] for f in embed["fields"]}
        self.assertEqual(fields["⏳ Раздаётся"], "срок не указан — успейте забрать")


class StateTests(unittest.TestCase):
    def test_is_new_offer(self):
        offer = epic_offer()
        self.assertTrue(fg.is_new_offer(offer, {}))
        sent = {offer.key: {"ends_at": offer.ends_at.isoformat()}}
        self.assertFalse(fg.is_new_offer(offer, sent))

    def test_same_steam_game_in_a_new_giveaway_is_new_again(self):
        offer = steam_offer()
        old = {offer.key: {"ends_at": "2026-05-01T17:00:00+00:00"}}
        self.assertTrue(fg.is_new_offer(offer, old))
        recent = {offer.key: {"ends_at": (offer.ends_at - timedelta(hours=2)).isoformat()}}
        self.assertFalse(fg.is_new_offer(offer, recent))  # тот же период, дата чуть уточнилась

    def test_select_new_filters_and_sorts(self):
        expired = epic_offer(key="epic:old", title="Old", ends_at=NOW - timedelta(minutes=1))
        steam = steam_offer()
        epic = epic_offer()
        sent = {"epic:abc123": {"ends_at": epic.ends_at.isoformat()}}
        fresh = fg.select_new([expired, steam, epic], sent, NOW)
        self.assertEqual([o.key for o in fresh], ["steam:222621"])

        epic2 = epic_offer(key="epic:def456", title="Fresh", ends_at=NOW + timedelta(hours=5))
        steam2 = steam_offer(key="steam:1", title="No end", ends_at=None)
        fresh = fg.select_new([steam2, epic2, steam], {}, NOW)
        self.assertEqual([o.key for o in fresh], ["epic:def456", "steam:222621", "steam:1"])

    def test_state_roundtrip_and_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            self.assertEqual(fg.load_state(path), {})
            fg.save_state(path, {"a": {"ends_at": None}}, NOW)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["last_run"], NOW.isoformat())
            self.assertEqual(fg.load_state(path), {"a": {"ends_at": None}})
            self.assertFalse(path.with_suffix(".json.tmp").exists())

            path.write_text("{broken", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                fg.load_state(path)
            path.write_text('{"sent": []}', encoding="utf-8")
            with self.assertRaises(RuntimeError):
                fg.load_state(path)


class RunTests(unittest.TestCase):
    def test_run_posts_only_new_and_persists_state(self):
        offers = [epic_offer(), steam_offer()]
        errors: list[str] = []
        calls: list[dict] = []

        def fake_collect():
            return list(offers), list(errors)

        def fake_post(url, embed):
            calls.append(embed)

        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state.json"
            rc = fg.run("https://example.invalid/webhook", state, now=NOW, collect=fake_collect, post=fake_post)
            self.assertEqual(rc, 0)
            self.assertEqual([c["title"] for c in calls], ["Demonic Mahjong", "The Holiday Express"])
            saved = fg.load_state(state)
            self.assertEqual(set(saved), {"epic:abc123", "steam:222621"})
            self.assertEqual(saved["steam:222621"]["ends_at"], "2027-01-04T18:00:00+00:00")

            # Повторный запуск: новых игр нет, ничего не отправляем.
            rc = fg.run("https://example.invalid/webhook", state, now=NOW, collect=fake_collect, post=fake_post)
            self.assertEqual(rc, 0)
            self.assertEqual(len(calls), 2)

            # Новая игра появляется — уходит только она.
            offers.append(epic_offer(key="epic:new", title="New Game"))
            rc = fg.run("https://example.invalid/webhook", state, now=NOW, collect=fake_collect, post=fake_post)
            self.assertEqual(rc, 0)
            self.assertEqual([c["title"] for c in calls], ["Demonic Mahjong", "The Holiday Express", "New Game"])

    def test_failed_post_keeps_previous_progress(self):
        offers = [epic_offer(), steam_offer()]
        posted: list[str] = []

        def fake_post(url, embed):
            if embed["title"] == "The Holiday Express":
                raise fg.WebhookError("boom")
            posted.append(embed["title"])

        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state.json"
            with self.assertRaises(fg.WebhookError):
                fg.run(
                    "https://example.invalid/webhook",
                    state,
                    now=NOW,
                    collect=lambda: (list(offers), []),
                    post=fake_post,
                )
            self.assertEqual(posted, ["Demonic Mahjong"])
            self.assertEqual(set(fg.load_state(state)), {"epic:abc123"})  # Steam догонит в следующий раз

    def test_source_error_sends_what_it_can_and_returns_nonzero(self):
        posted: list[str] = []
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state.json"
            rc = fg.run(
                "https://example.invalid/webhook",
                state,
                now=NOW,
                collect=lambda: ([epic_offer()], ["steam: timeout"]),
                post=lambda url, embed: posted.append(embed["title"]),
            )
            self.assertEqual(rc, 1)
            self.assertEqual(posted, ["Demonic Mahjong"])

    def test_missing_webhook_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(fg.WebhookError):
                fg.run("", Path(tmp) / "state.json", now=NOW, collect=lambda: ([], []), post=lambda u, e: None)


class FakeResponse:
    def __init__(self, status_code: int, body: dict | None = None, headers: dict | None = None):
        self.status_code = status_code
        self._body = body or {}
        self.headers = headers or {}
        self.text = json.dumps(self._body)

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls: list[dict] = []

    def post(self, url, **kwargs):
        self.calls.append({"url": url, **kwargs})
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class WebhookTests(unittest.TestCase):
    def test_post_embed_payload(self):
        sess = FakeSession([FakeResponse(200, {"id": "1"})])
        embed = fg.build_embed(epic_offer(), NOW)
        fg.post_embed("https://discord.com/api/webhooks/1/token", embed, session=sess)
        call = sess.calls[0]
        self.assertEqual(call["params"], {"wait": "true"})
        self.assertEqual(call["json"]["username"], fg.WEBHOOK_USERNAME)
        self.assertEqual(call["json"]["embeds"], [embed])
        self.assertEqual(call["json"]["allowed_mentions"], {"parse": []})

    def test_post_embed_retries_on_429_and_5xx(self):
        sess = FakeSession(
            [
                FakeResponse(429, {"retry_after": 1.5, "message": "rate limited"}),
                FakeResponse(502, {"message": "bad gateway"}),
                FakeResponse(204),
            ]
        )
        with mock.patch.object(fg.time, "sleep") as sleep:
            fg.post_embed("https://discord.com/api/webhooks/1/token", {"title": "x"}, session=sess)
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [1.5, 4])

    def test_post_embed_gives_up_and_reports_error(self):
        sess = FakeSession([FakeResponse(401, {"message": "Invalid Webhook Token"})])
        with self.assertRaises(fg.WebhookError) as ctx:
            fg.post_embed("https://discord.com/api/webhooks/1/token", {"title": "x"}, session=sess)
        self.assertIn("401", str(ctx.exception))
        self.assertEqual(len(sess.calls), 1)  # 401 не повторяем

        sess = FakeSession([FakeResponse(500), FakeResponse(500), FakeResponse(500)])
        with mock.patch.object(fg.time, "sleep"):
            with self.assertRaises(fg.WebhookError):
                fg.post_embed("https://discord.com/api/webhooks/1/token", {"title": "x"}, session=sess)
        self.assertEqual(len(sess.calls), 3)


if __name__ == "__main__":
    unittest.main()
