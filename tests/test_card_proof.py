import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import card_proof as proof
import llm

NOW = datetime(2026, 12, 2, 18, 0, tzinfo=timezone.utc)
PLAY = {'id': 'NBA-1', 'player': "De'Aaron Fox", 'line': 14.5, 'direction': 'under', 'stat': 'pts', 'odds': -122,
        'book': 'DraftKings', 'riskUnits': 1}
SEEN = {'bets': [{'player': "DE'AARON FOX", 'bet': 'UNDER 14.5 POINTS'}], 'odds': '−122', 'book': 'DRAFTKINGS', 'risk_units': '1u'}


def model(*answers):
    """A stand-in for the local model that gives each answer in turn, then repeats the last."""
    left = list(answers)

    def send(url, body, headers, timeout):
        answer = left.pop(0) if len(left) > 1 else left[0]
        if isinstance(answer, Exception):
            raise answer
        return json.dumps({'message': {'content': json.dumps(answer)}}).encode()
    return send


class CardProof(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.lines, self.alerts = [], []

    def sweep(self, send, posts=None, now=NOW, plays=None):
        posts = posts if posts is not None else [{'id': 'NBA-1', 'kind': 'buffer:nba-trial', 'postedAt': '2026-12-02T17:20:00Z',
                                                  'discord': {'image': 'https://keenkooks.com/data/cards/fox.png'}}]
        proof.sweep({'posts': posts}, plays or (lambda: {'NBA-1': PLAY}), now, log=self.lines.append,
                    alert=lambda *words: self.alerts.append(words), conf=self.tmp.name, send=send, fetch=lambda url: b'png')

    def test_a_matching_card_is_read_once_and_says_nothing(self):
        self.sweep(model(SEEN))
        self.assertEqual(self.lines, ['card proof: NBA-1 matches the play'])
        self.sweep(model(AssertionError('read twice')))
        self.assertEqual((len(self.lines), self.alerts), (1, []))

    def test_every_wrong_part_is_named(self):
        for change, what in ((dict(line=15.5), 'line'), (dict(direction='over'), 'side'), (dict(stat='reb'), 'stat'),
                             (dict(odds=-120), 'price'), (dict(book='FanDuel'), 'book'), (dict(riskUnits=2), 'stake'),
                             (dict(player='Trae Young'), 'name')):
            found = proof.differences(dict(PLAY, **change), SEEN)
            self.assertTrue(any(key.endswith(what) for key in found), (change, found))
        self.assertEqual(proof.differences(PLAY, SEEN), {})

    def test_the_owner_hears_only_when_two_looks_agree(self):
        wrong = dict(SEEN, odds='-112')
        self.sweep(model(wrong, SEEN))
        self.assertEqual(self.alerts, [])
        Path(self.tmp.name, 'card-proof.json').unlink()
        self.sweep(model(wrong, dict(wrong, book='DraftKings')))
        self.assertEqual(self.alerts, [("Kook'n card looks wrong", "De'Aaron Fox: price printed '-112', expected -122")])

    def test_a_busy_model_tries_again_and_old_posts_are_left_alone(self):
        self.sweep(model(llm.LLMUnavailable('busy')))
        self.assertIn('tried again on the next pass', self.lines[0])
        self.sweep(model(SEEN))
        self.assertEqual(self.lines[1], 'card proof: NBA-1 matches the play')
        Path(self.tmp.name, 'card-proof.json').unlink()

        def never():
            raise AssertionError('nothing new, nothing loaded')
        self.sweep(model(SEEN), now=NOW + timedelta(hours=4), plays=never)
        self.assertEqual(len(self.lines), 2)

    def test_football_names_come_from_the_title_and_tickets_are_skipped(self):
        football = {'title': 'Kyle Pitts Sr. OVER 3.5 receptions', 'athleteId': '4360248', 'line': 3.5, 'direction': 'over',
                    'market': 'rec', 'odds': 124, 'book': 'FanDuel', 'riskUnits': 1}
        self.assertEqual(proof.differences(football, {'bets': [{'player': 'Kyle Pitts Sr.', 'bet': 'OVER 3.5 CATCHES'}],
                                                      'odds': '+124', 'book': 'FanDuel', 'risk_units': '1u'}), {})
        self.sweep(model(AssertionError('a ticket was read')), plays=lambda: {'NBA-1': dict(PLAY, legs=[PLAY, PLAY])})
        self.assertEqual((self.lines, self.alerts), ([], []))


if __name__ == '__main__':
    unittest.main()
