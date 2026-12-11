import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import tahmin_kayit_v241 as j


class JournalTimingTests(unittest.TestCase):
    history = [{"no": 74807, "dt": "2026-12-11T19:07", "nums": range(1, 21)}]
    result = {"no": 74808, "dt": "2026-12-11T19:12", "nums": range(1, 21)}
    picks = {"model": "V243", "pink": list(range(1, 11)), "yellow": list(range(11, 21))}
    receipt = {"commit": {"sha": "commit", "committer": {"date": "2026-12-11T16:11:01Z"}},
               "content": {"sha": "blob"}}

    def sync(self, date, entries=None, history=None, receipt=None):
        with patch.object(j, "datetime", wraps=datetime) as clock, \
                patch.object(j, "read_journal", return_value=(entries or [], "start")), \
                patch.object(j, "_save", return_value=receipt or self.receipt) as save:
            clock.now.return_value = datetime.fromisoformat(date)
            out = j.sync_journal(history or self.history, self.picks)
            return out, save.call_count

    def test_midnight_and_overnight(self):
        for date, expected in [
            ("2026-12-11T23:57", "2026-12-11T21:02:00+00:00"),
            ("2026-12-12T01:02", "2026-12-12T04:02:00+00:00"),
        ]:
            self.assertEqual(j.next_draw_time({"dt": date}).isoformat(), expected)

    def test_stale_and_deadline_do_not_lock(self):
        for date in ("2026-12-11T16:12:00+00:00", "2026-12-11T16:35:43+00:00"):
            self.assertEqual(self.sync(date), ([], 0))

    def test_legacy_scored_is_not_live(self):
        legacy = {"status":"scored", "result_dt":"2026-12-11T15:32",
                  "created_utc":"2026-12-11T12:45:18+00:00", "target_no":74764}
        self.assertNotIn(legacy, j.live_scored([legacy]))
        self.assertTrue(j.journal_label(legacy).startswith("GERİYE DÖNÜK"))

    def test_valid_lock_and_scoring(self):
        entries, writes = self.sync("2026-12-11T16:11:00+00:00")
        self.assertEqual(writes, 2)
        self.assertEqual(j.journal_label(entries[0], datetime(2026,12,11,16,11,tzinfo=timezone.utc)),
                         "ÖNCEDEN KİLİTLENDİ")
        entries, writes = self.sync("2026-12-11T16:18:00+00:00", entries, self.history + [self.result])
        self.assertEqual(writes, 1)
        self.assertEqual(len(j.live_scored(entries, "V243")), 1)
        self.assertEqual(entries[0]["pink_hits"], 10)
        self.assertEqual(entries[0]["yellow_hits"], 10)
        self.assertEqual(entries[0]["actual20"], list(range(1,21)))
        self.assertEqual(entries[0]["actual20_transition"]["retained"], list(range(1,21)))
        self.assertEqual(len(entries[0]["pink_hit_features"]), 10)
        self.assertEqual(entries[0]["pink_hit_features"][0]["number"], 1)
        self.assertEqual(entries[0]["yellow_hit_features"][0]["band"], 2)
        self.assertIsNone(entries[0]["pink_hit_features"][0]["pool"])
        self.assertEqual(entries[0]["pink_hit_features"][0]["G_before"], 1)
        self.assertEqual(len(set(entries[0]["random"])), 10)
        self.assertEqual(entries[0]["random_hits"], len(set(entries[0]["random"]) & set(range(1,21))))

    def test_late_github_confirmation_never_live(self):
        receipt = {"commit":{"sha":"late", "committer":{"date":"2026-12-11T16:12:00Z"}},
                   "content":{"sha":"blob"}}
        entries, _ = self.sync("2026-12-11T16:11:59.950+00:00", receipt=receipt)
        entries, _ = self.sync("2026-12-11T16:18:00+00:00", entries, self.history + [self.result])
        self.assertEqual(j.live_scored(entries), [])

    def test_missing_result_can_be_reconciled_later(self):
        entries, _ = self.sync("2026-12-11T16:11:00+00:00")
        jump = {"no":74809,"dt":"2026-12-11T19:17","nums":range(1,21)}
        entries, _ = self.sync("2026-12-11T16:25:00+00:00", entries, self.history+[jump])
        self.assertEqual(j.journal_label(entries[0]), "SONUÇ EKSİK")
        entries, _ = self.sync("2026-12-11T16:25:00+00:00", entries, self.history+[self.result,jump])
        self.assertEqual(len(j.live_scored(entries)), 1)

    def test_shifted_draw_timestamp_is_excluded(self):
        entries, _ = self.sync("2026-12-11T16:11:00+00:00")
        shifted = dict(self.result, dt="2026-12-11T19:17")
        entries, _ = self.sync("2026-12-11T16:25:00+00:00", entries, self.history+[shifted])
        self.assertEqual(j.live_scored(entries), [])

    def test_real_transition_does_not_bridge_missing_draw(self):
        summary = j.real_transition(self.history[0], dict(self.result, nums=range(11,31)))
        self.assertEqual(summary["retained"], list(range(11,21)))
        self.assertEqual(summary["departed"], list(range(1,11)))
        self.assertEqual(summary["arrived"], list(range(21,31)))
        self.assertIsNone(j.real_transition(self.history[0], dict(self.result, no=74809)))

    def test_lock_is_immutable_on_rerun(self):
        entries, _ = self.sync("2026-12-11T16:11:00+00:00")
        again, writes = self.sync("2026-12-11T16:11:30+00:00", entries)
        self.assertEqual(writes, 0)
        self.assertEqual(again, entries)


if __name__ == "__main__":
    unittest.main()
