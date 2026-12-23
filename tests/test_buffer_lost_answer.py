import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import buffer_post as b

NOW = datetime(2026, 12, 23, 18, 30, tzinfo=timezone.utc)
BET = 'James Harden OVER 4.5 rebounds (-101, DraftKings)'
TEXT = f'NBA Picks\n{BET}\n\n21+ only'
OLD = {'id': 'old', 'status': 'sent', 'dueAt': '2026-12-22T15:00:00Z', 'text': 'Another post'}


class LostAnswerTests(unittest.TestCase):
    def resolve(self, rows, entry=None, recorded=True, error=None, **changes):
        entry = entry or {'id': 'NBA-1', 'kind': 'buffer:nba-trial', 'nbaDiscordOnly': True, 'queuedText': TEXT,
                          'bufferUncertain': {'at': '2026-12-23T18:02:01Z', 'error': 'URLError', 'emptyChecks': 1,
                                              'checkedAt': '2026-12-23T18:20:00Z'}}
        entry.update(changes)
        reply = {'posts': {'edges': [{'node': row} for row in rows]}}
        with mock.patch.object(b, 'x_channel', return_value={'id': 'x'}), \
                mock.patch.object(b, 'organization_id', return_value='o'), \
                mock.patch.object(b, 'graphql', side_effect=error, return_value=reply) as call, \
                mock.patch('nba_trial_runtime.record_past_due_rejection', return_value=recorded) as record:
            b.resolve_lost_answers({'posts': [entry]}, NOW, key='k', log=lambda *_: None)
        return entry, call.call_count, record.call_count

    def test_a_post_buffer_has_keeps_its_id_and_is_never_sent_again(self):
        entry, _, recorded = self.resolve([{'id': 'p1', 'status': 'scheduled', 'dueAt': '2026-12-23T18:05:00Z', 'text': TEXT}, OLD])
        self.assertEqual((entry['bufferPostId'], entry['nbaDiscordOnly'], recorded), ('p1', False, 0))
        self.assertNotIn('bufferUncertain', entry)

    def test_a_post_buffer_never_got_may_try_once_more(self):
        entry, _, recorded = self.resolve([OLD])
        self.assertEqual(recorded, 1)
        self.assertNotIn('bufferUncertain', entry)
        self.assertNotIn('bufferPostId', entry)

    def test_one_empty_look_or_an_early_one_is_not_proof(self):
        first, _, recorded = self.resolve([OLD], bufferUncertain={'at': '2026-12-23T18:02:01Z'})
        self.assertEqual((first['bufferUncertain']['emptyChecks'], recorded), (1, 0))
        early = self.resolve([OLD], bufferUncertain={'at': '2026-12-23T18:15:00Z', 'emptyChecks': 3})
        self.assertEqual(early[2], 0)

    def test_an_older_post_with_the_same_words_is_not_this_one(self):
        entry, _, recorded = self.resolve([dict(OLD, text=TEXT)])
        self.assertNotIn('bufferPostId', entry)
        self.assertEqual(recorded, 1)

    def test_anything_uncertain_stays_held(self):
        same_bet = {'id': 'p2', 'status': 'sent', 'dueAt': '2026-12-23T18:05:00Z', 'text': f'Different words\n{BET}'}
        recent = dict(OLD, dueAt='2026-12-23T18:01:00Z')
        for rows in ([same_bet, OLD], [], [recent]):
            entry, _, recorded = self.resolve(rows)
            self.assertIn('bufferUncertain', entry)
            self.assertEqual(recorded, 0)
        self.assertIn('bufferUncertain', self.resolve([OLD], error=b.BufferError('down'))[0])
        self.assertIn('bufferUncertain', self.resolve([OLD], kind='buffer:play')[0])
        self.assertIn('bufferUncertain', self.resolve([OLD], recorded=False)[0])

    def test_it_waits_five_minutes_and_ignores_settled_rows(self):
        fresh = b.gates.stamp(NOW - timedelta(minutes=2))
        self.assertEqual(self.resolve([OLD], bufferUncertain={'at': fresh})[1], 0)
        self.assertEqual(self.resolve([OLD], sentAt='x')[1], 0)


if __name__ == '__main__':
    unittest.main()
