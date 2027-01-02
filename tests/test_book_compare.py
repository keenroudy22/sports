"""Jan 2: Mateer over 39.5 went out at FanDuel while 29.5 sat in our own store at another book."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import book_compare as b
import football_pick_check
import football_reviewed_props as football
import nba_reviewed_props as nba
import run

NOW = datetime(2027, 1, 2, 12, 20, tzinfo=timezone.utc)
SHARP = 'https://api.sharpapi.io/api/v1/odds (key withheld)'
ODDS = 'https://api.the-odds-api.com/v4 (key withheld)'


def book(stat, player, line, over, under=None, **extra):
    return {'title': None, 'markets': {stat: {player: dict(line=line, over=over, under=under, **extra)}}}


def row(read, books, source=SHARP):
    return {'gameId': 'CFB-1', 'kickoff': '2027-01-02T17:00Z', 'retrievedAt': read, 'source': source, 'books': books}


MATEER = [
    row('2027-01-02T11:45:07Z', {'fanduel': book('rushYds', 'John Mateer', 39.5, -114, -114),
                                 'hardrockbet': book('rushYds', 'John Mateer', 29.5, -135, 100)}, ODDS),
    row('2027-01-02T12:13:30Z', {'fanduel': book('rushYds', 'John Mateer', 39.5, -114, -114,
                                                 alternates=[{'line': 29.5, 'over': -192}]),
                                 'hardrockbet': book('rushYds', 'John Mateer', 29.5, -135, 100)})]
DK = book('rushYds', 'Dilin Jones + Aiden Flora', 124.5, -121)
DK['markets']['rushYds']['Aiden Flora'] = {'line': 119.5, 'over': -103, 'alternates': [{'line': 109.5, 'over': -138}]}
FLORA = [row('2027-01-02T12:13:30Z', {'draftkings': DK, 'fanduel': book('rushYds', 'Aiden Flora', 105.5, -114, -114)})]


def pick(line, odds, title='FanDuel', side='over'):
    return {'gameIds': ['CFB-1'], 'athleteId': '7', '_player': 'John Mateer', 'market': 'rushYds', 'direction': side,
            'book': title, 'line': line, 'odds': odds}


def context(rows):
    return SimpleNamespace(prop_odds_history={'CFB-1': rows}, prop_odds={'CFB-1': rows[-1]}, odds={}, names={'7': 'John Mateer'})


class Compare(unittest.TestCase):
    def test_mateer_is_held_and_an_explanation_lets_it_through(self):
        ctx = context(MATEER)
        held = football.book_gap_refusal(pick(39.5, -114), ctx, NOW, 'John Mateer')
        self.assertIn('Hard Rock Bet over 29.5 -135 (read Sat 6:45 AM ET)', held)      # the feed's own read, not the copy's
        self.assertIn('bookGapReason', held)
        self.assertIn('bookGapReason', football.book_gap_refusal(pick(39.5, -114), ctx, NOW, 'John Mateer', 'ok'))
        self.assertIsNone(football.book_gap_refusal(pick(39.5, -114), ctx, NOW, 'John Mateer',
                                                    'Their number predates the new play caller.'))

    def test_mateer_under_at_the_high_number_is_fine(self):
        self.assertIsNone(football.book_gap_refusal(pick(39.5, -114, side='under'), context(MATEER), NOW, 'John Mateer'))

    def test_floras_one_sided_number_is_not_a_fourteen_yard_gap(self):
        # DraftKings' real main was 102+ (-118); the stored 119.5 was its 120+ alternate.
        offers = b.quotes(FLORA, 'Aiden Flora', NOW)
        self.assertEqual(b.warnings(offers, 'rushYds'), [])
        self.assertIsNone(football.book_gap_refusal(pick(105.5, -114), context(FLORA), NOW, 'Aiden Flora'))
        self.assertIsNone(football.book_gap_refusal(pick(119.5, -103, 'DraftKings'), context(FLORA), NOW, 'Aiden Flora'))
        self.assertIn('over only, unconfirmed main line', b.lines(offers, 'over')[1])

    def test_a_one_sided_number_is_compared_at_a_shared_rung_by_price(self):
        fanduel = book('rushYds', 'Aiden Flora', 105.5, -114, -114, alternates=[{'line': 109.5, 'over': -102}])
        offers = b.quotes([row('2027-01-02T12:13:30Z', {'draftkings': DK, 'fanduel': fanduel})], 'Aiden Flora', NOW)
        words = b.warnings(offers, 'rushYds')
        self.assertEqual(len(words), 1)
        self.assertIn('WORSE PRICE at the same number for the over: DraftKings over 109.5 -138', words[0])
        self.assertIn('FanDuel over 109.5 -102', words[0])
        import book_gaps
        one = {'recYds': {'A B': {'line': 20.5, 'over': -110}}}
        two = {'recYds': {'A B': {'line': 12.5, 'over': -110, 'under': -110}}}
        self.assertEqual(book_gaps.compare({'draftkings': one, 'fanduel': two}), [])
        one['recYds']['A B']['under'] = -115
        self.assertEqual(len(book_gaps.compare({'draftkings': one, 'fanduel': two})), 1)

    def test_a_combined_bet_is_never_one_players_line(self):
        found = b.quotes(FLORA, 'Aiden Flora', NOW)
        self.assertEqual(sorted((q['book'], q['line']) for q in found), [('DraftKings', 119.5), ('FanDuel', 105.5)])
        self.assertEqual({q['book']: b.one_sided(q) for q in found}, {'DraftKings': 'over only', 'FanDuel': None})
        only_combo = [row('2027-01-02T12:13:30Z', {'draftkings': book('rushYds', 'Dilin Jones + Aiden Flora', 124.5, -121)})]
        for name in ('Aiden Flora', 'Dilin Jones', 'Flora', 'Dilin Jones + Aiden Flora', ''):
            self.assertEqual(b.quotes(only_combo, name, NOW), [])

    def test_a_small_edge_or_an_old_price_does_not_hold(self):
        small = [row('2027-01-02T12:13:30Z', {'fanduel': book('rushYds', 'John Mateer', 39.5, -114, -114),
                                              'draftkings': book('rushYds', 'John Mateer', 38.5, -118)})]
        self.assertIsNone(football.book_gap_refusal(pick(39.5, -114), context(small), NOW, 'John Mateer'))
        later = NOW + timedelta(hours=7)
        self.assertIsNone(football.book_gap_refusal(pick(39.5, -114), context(MATEER), later, 'John Mateer'))

    def test_each_book_is_read_from_its_newest_row_and_keeps_its_ladder(self):
        rows = [*MATEER, row('2027-01-02T12:15:00Z', {'fanduel': book('rushYds', 'John Mateer', 37.5, -114, -114),
                                                      'hardrockbet': book('rushYds', 'Someone Else', 9.5, -110, -110)}, ODDS)]
        found = {q['key']: q for q in b.quotes(rows, 'John Mateer', NOW)}
        self.assertEqual((found['fanduel']['line'], found['fanduel']['alternates'][0]['line']), (37.5, 29.5))
        self.assertEqual(found['fanduel']['ladderAt'][:16], '2027-01-02T12:13')
        old = [dict(MATEER[1], retrievedAt='2027-01-02T04:00:00Z'), rows[-1]]
        self.assertEqual(b.quotes(old, 'John Mateer', NOW)[0]['alternates'], [])      # hours behind its line: dropped
        self.assertNotIn('hardrockbet', found)      # its newest row no longer lists him: pulled, not current

    def test_the_note_never_claims_the_only_book(self):
        self.assertTrue(run.quoted_elsewhere(pick(39.5, -114), context(MATEER), 'CFB-1', 'rushYds', 'FanDuel', NOW))
        alone = [row('2027-01-02T12:13:30Z', {'fanduel': MATEER[0]['books']['fanduel']})]
        self.assertFalse(run.quoted_elsewhere(pick(39.5, -114), context(alone), 'CFB-1', 'rushYds', 'FanDuel', NOW))

    def test_nba_uses_the_same_hold(self):
        seen = {'eventId': 'NBA-9', 'athleteId': '7', 'stat': 'pts', 'sourceAt': '2027-01-02T12:00:00Z'}
        rows = [dict(seen, book='FanDuel', line=24.5, over=-110, under=-110),
                dict(seen, book='BetMGM', line=21.5, over=-115, under=-105)]
        play = {'eventId': 'NBA-9', 'athleteId': '7', 'stat': 'pts', 'direction': 'over', 'book': 'FanDuel', 'line': 24.5, 'odds': -110}
        self.assertIn('BetMGM over 21.5', nba.book_gap_refusal(play, NOW, rows))
        self.assertIsNone(nba.book_gap_refusal(play, NOW, rows, 'Their number is from before the scratch.'))
        self.assertIsNone(nba.book_gap_refusal(dict(play, direction='under'), NOW, rows))

    def test_pick_check_prints_every_book_with_its_time(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ('data/boxscores', 'data/prop-odds', 'site/data'):
                (root / name).mkdir(parents=True)
            (root / 'data/prop-odds/cfb-2026.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in MATEER))
            final = {'eventId': '1', 'kickoff': '2026-11-28T17:00Z', 'home': {'id': '1'}, 'away': {'id': '2'},
                     'players': [{'id': '7', 'name': 'John Mateer', 'team': '1', 'car': 19, 'rushYds': 59, 'att': 30}]}
            (root / 'data/boxscores/cfb-2026.jsonl').write_text(json.dumps(final) + '\n')
            report = football_pick_check.check('John Mateer', NOW, root)
            with patch.object(football_pick_check, 'opponent', return_value=(None, None, [])):
                words = football_pick_check.text(report, root)
        self.assertIn('Hard Rock Bet (compare only, we do not pick there): o29.5 -135', words)
        self.assertIn('read Sat 6:45 AM ET', words)
        self.assertIn('FanDuel alt: o29.5 -192', words)
        self.assertIn('THE WORST NUMBER for the over: FanDuel over 39.5 -114', words)


if __name__ == '__main__':
    unittest.main()
