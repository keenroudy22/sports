"""Owner, Dec 1: "You need to check other markets for better lines." DraftKings and FanDuel, shopped."""
import copy
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import line_shop
import nba_prop_release
import nba_prop_settlement
import nba_reviewed_props as n
import nba_trial


def offer(book, line, over, under, **extra):
    return dict(book=book, line=line, over=over, under=under, **extra)


class Values(unittest.TestCase):
    def test_a_free_point_at_the_same_price_wins(self):
        # Dec 1: Ayo Dosunmu over 20.5 -111 at DraftKings, over 19.5 -111 at FanDuel.
        dk, fd = offer('DraftKings', 20.5, -111, -115), offer('FanDuel', 19.5, -111, -118)
        self.assertIs(line_shop.better(dk, [dk, fd], 'over'), fd)
        self.assertIsNone(line_shop.better(fd, [dk, fd], 'over'))
        self.assertIs(line_shop.best([dk, fd], 'over'), fd)
        self.assertEqual(line_shop.describe(fd, 'over'), 'FanDuel over 19.5 -111')
        # The same comparison favors DraftKings' higher number for the under.
        self.assertIs(line_shop.best([dk, fd], 'under'), dk)

    def test_same_line_better_price_wins_and_exact_ties_keep_draftkings(self):
        dk, fd = offer('DraftKings', 4.5, -125, +100), offer('FanDuel', 4.5, -105, -120)
        self.assertIs(line_shop.better(dk, [dk, fd], 'over'), fd)
        # Even a cent better at the same number is the better bet.
        cent = offer('FanDuel', 4.5, -124, -101)
        self.assertIs(line_shop.better(dk, [dk, cent], 'over'), cent)
        same = offer('FanDuel', 4.5, -125, +100)
        self.assertIsNone(line_shop.better(dk, [dk, same], 'over'))
        self.assertIs(line_shop.best([same, dk], 'over'), dk)

    def test_an_easier_line_is_only_worth_its_real_cost(self):
        # Dec 1: Kelly Oubre Jr. DraftKings over 11.5 -102 vs FanDuel over 10.5 -128. Close; DraftKings stands.
        dk, fd = offer('DraftKings', 11.5, -102, -125), offer('FanDuel', 10.5, -128, -104)
        self.assertIsNone(line_shop.better(dk, [dk, fd], 'over'))
        self.assertIs(line_shop.best([dk, fd], 'over'), dk)

    def test_one_sided_offers_are_not_judged(self):
        alt = dict(book='DraftKings', line=2.5, over=-300)
        fd = offer('FanDuel', 3.5, -150, +120)
        self.assertIsNone(line_shop.better(alt, [alt, fd], 'over'))
        self.assertEqual([o for _, o in line_shop.values([alt, fd], 'over')], [fd])


class NBASpec(unittest.TestCase):
    NOW = n.RULEBOOK + timedelta(days=2)

    def setUp(self):
        # The stingy-defense hold is tested on its own (test_audit_pricing_repeats); keep these fixtures neutral.
        import pick_check
        from unittest import mock as _mock
        _stingy = _mock.patch.object(pick_check, 'stingy_over_refusal', return_value=None)
        _stingy.start()
        self.addCleanup(_stingy.stop)
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        kickoff = (self.NOW + timedelta(hours=6)).strftime('%Y-%m-%dT%H:%M:%SZ')
        self.game = dict(id='NBA-9', providerId='9', season=2027, seasonType='regular-season',
                         kickoff=kickoff, status='scheduled', teams={'home': {'id': '1'}, 'away': {'id': '2'}})
        (self.root / 'slate.json').write_text(json.dumps({'games': [self.game]}))
        seen = (self.NOW - timedelta(minutes=30)).strftime('%Y-%m-%dT%H:%M:%SZ')
        base = dict(eventId='NBA-9', athleteId='7', team='1', stat='pts', name='Ayo Dosunmu', sourceAt=seen,
                    currentRole={'games': 6, 'medianMinutes': 35})
        self.rows = [dict(base, book='DraftKings', line=20.5, over=-111, under=-115),
                     dict(base, book='FanDuel', line=19.5, over=-111, under=-118)]
        self.spec = dict(eventId='NBA-9', athleteId='7', stat='pts', direction='over',
                         review=dict(reviewer='kookn-desk', why='Edwards is out and he has played 35-plus minutes in three straight.',
                                     role='Starting guard with 35-plus minutes in three straight games.',
                                     countercase='Two games this month he scored under ten in 30-plus minutes.',
                                     sources=[dict(kind='stats', url='https://www.espn.com/nba/player/gamelog/_/id/7',
                                                   fact='Last three: 16, 27 and 34 points in 35, 37 and 38 minutes.',
                                                   checkedAt=seen)]))

    def build(self, spec):
        with patch.object(n.nba_player_props, 'build', return_value={'rows': copy.deepcopy(self.rows)}):
            return n.offer_from(spec, self.NOW, root=self.root)

    def test_no_book_named_takes_the_best_number(self):
        play = self.build(self.spec)
        self.assertEqual((play['book'], play['line'], play['odds'], play['oppositeOdds']), ('FanDuel', 19.5, -111, -118))
        self.assertTrue(play['id'].endswith('-over-fd'))

    def test_a_worse_named_book_switches_to_the_better_offer(self):
        # Owner, Dec 16: take the clearly better quote at the same or an easier number instead of refusing.
        for spec in (dict(self.spec, book='DraftKings'), dict(self.spec, line=20.5)):
            play = self.build(spec)
            self.assertEqual((play['book'], play['line'], play['odds']), ('FanDuel', 19.5, -111))
        # Never to plus money, and never to a harder number.
        self.rows[1].update(line=19.5, over=105, under=-135)
        self.assertEqual(self.build(dict(self.spec, book='DraftKings'))['book'], 'DraftKings')
        self.rows[1].update(line=21.5, over=-105, under=-118)
        self.assertEqual(self.build(dict(self.spec, book='DraftKings'))['line'], 20.5)

    def test_the_switch_keeps_a_reason_that_names_its_number(self):
        spec = copy.deepcopy(self.spec)
        spec['review']['why'] = "I'm taking Dosunmu over 20.5 with Edwards out and 35-plus minutes."
        self.rows[0]['over'] = -130          # FanDuel's easier 19.5 is better, but the reason names 20.5
        play = self.build(dict(spec, book='DraftKings'))
        self.assertEqual((play['book'], play['line']), ('DraftKings', 20.5))
        self.rows[1].update(line=20.5, over=-111, under=-115)   # the same number at a better price: switch
        play = self.build(dict(spec, book='DraftKings'))
        self.assertEqual((play['book'], play['line'], play['odds']), ('FanDuel', 20.5, -111))

    def test_a_source_fact_in_desk_shorthand_is_refused_before_admission(self):
        spec = copy.deepcopy(self.spec)
        spec['review']['sources'][0]['fact'] = 'Brooklyn allows 16.2 rebounds a game to forwards in the desk box-score comparison.'
        with self.assertRaises(ValueError) as caught:
            self.build(spec)
        self.assertIn('the desk', str(caught.exception))

    def test_a_reason_written_for_another_line_is_refused(self):
        spec = copy.deepcopy(self.spec)
        spec['review']['why'] = "I'm taking Dosunmu over 20.5 with Edwards out and 35-plus minutes."
        with self.assertRaises(ValueError) as caught:
            self.build(spec)
        self.assertIn('reason names another line', str(caught.exception))

    def test_unders_and_missing_offers(self):
        play = self.build(dict(self.spec, direction='under'))
        self.assertEqual((play['book'], play['line']), ('DraftKings', 20.5))
        self.assertTrue(play['id'].endswith('-under-dk'))
        with self.assertRaises(ValueError) as caught:
            self.build(dict(self.spec, book='FanDuel', line=18.5))
        self.assertIn('Current numbers: DraftKings over 20.5 -111, FanDuel over 19.5 -111', str(caught.exception))

    def test_fanduel_original_passes_admission_and_audit(self):
        play = self.build(self.spec)
        self.assertEqual(play['sourceReview']['reviewer'], 'kookn-desk')
        current = [r for r in self.rows if r['book'] == 'FanDuel']
        (self.root / 'injuries-current.json').write_text(json.dumps({}))
        with patch.object(n.nba_capture, 'availability_for_game', return_value=([], {})):
            self.assertIsNone(n.refusal(play, self.NOW, root=self.root, current=current))
        # Dec 2: the review passed and the old DraftKings-only check in the NBA ledger still refused every FanDuel straight.
        with patch.object(n, 'refusal', return_value=None):
            self.assertEqual(nba_trial.evaluate(play, [], self.NOW), [])
            self.assertIn('market/book hold', nba_trial.evaluate(dict(play, book='BetMGM'), [], self.NOW))
            self.assertIn('market/book hold', nba_trial.evaluate(dict(play, selectionMethod=None), [], self.NOW))
        published = dict(play, publishedAt=(self.NOW + timedelta(minutes=5)).strftime('%Y-%m-%dT%H:%M:%SZ'))
        self.assertTrue(n.audit_original(published))
        self.assertFalse(n.audit_original(dict(published, id=published['id'][:-3] + '-dk')))
        self.assertFalse(n.audit_original(dict(published, book='BetMGM')))


class MarketTurned(NBASpec):
    """Owner, Dec 1: "some of the best bets weve taken today have turned for the worst in odds.. dont love that."
    A side the market has already turned against since it opened is refused at admission."""

    def opened(self, book, line, over, under, hours=10):
        kickoff = self.game['kickoff']
        for row in self.rows:
            row['kickoff'] = kickoff
        at = self.NOW - timedelta(hours=hours)
        folder = self.root / 'player-quotes'
        folder.mkdir(exist_ok=True)
        quote = dict(kind='main', eventId='9', athleteId='7', stat='pts', book=book, line=line, over=over, under=under,
                     retrievedAt=at.strftime('%Y-%m-%dT%H:%M:%SZ'), kickoff=kickoff)
        with (folder / f'nba-2027-{at.date().isoformat()}.jsonl').open('a') as handle:
            handle.write(json.dumps(quote) + '\n')

    def test_a_full_point_against_the_over_is_refused_and_the_under_is_not(self):
        self.opened('FanDuel', 20.5, -115, -111)            # FanDuel opened 20.5; the over is now 19.5
        with self.assertRaises(ValueError) as caught:
            self.build(self.spec)
        self.assertIn('moved against this side since it opened: FanDuel over 20.5 -115 is now over 19.5 -111', str(caught.exception))
        self.assertEqual(self.build(dict(self.spec, direction='under'))['line'], 20.5, 'the move favored the under')

    def test_a_price_slide_of_four_points_is_refused_but_a_small_one_is_not(self):
        self.opened('FanDuel', 19.5, -140, 110)
        with self.assertRaises(ValueError) as caught:
            self.build(self.spec)
        self.assertIn('less likely', str(caught.exception))

    def test_a_small_slide_and_a_move_our_way_pass(self):
        self.opened('FanDuel', 19.5, -120, -105)             # about three points: allowed
        self.assertEqual(self.build(self.spec)['line'], 19.5)

    def test_the_first_quote_of_the_day_is_the_opener(self):
        self.opened('FanDuel', 18.5, -110, -118, hours=12)   # opened lower: the over's number went up, our way
        self.opened('FanDuel', 20.5, -115, -111, hours=5)    # a later move is not the opener
        self.assertEqual(self.build(self.spec)['line'], 19.5)


class FootballShop(unittest.TestCase):
    def ctx(self, dk, fd):
        from types import SimpleNamespace
        books = {'draftkings': {'title': 'DraftKings', 'markets': {'rec': {'Chuba Hubbard': dk}}},
                 'fanduel': {'title': 'FanDuel', 'markets': {'rec': {'Chuba Hubbard Jr.': fd}}}}
        return SimpleNamespace(prop_odds={'NFL-1': {'books': books}})

    def candidate(self, book, line, odds, side='over'):
        return {'gameIds': ['NFL-1'], 'market': 'rec', 'direction': side, 'book': book, 'line': line, 'odds': odds}

    def test_a_better_fanduel_number_is_named(self):
        import football_reviewed_props as f
        ctx = self.ctx({'line': 3.5, 'over': -135, 'under': 105},
                       {'line': 3.5, 'over': -115, 'under': -110, 'alternates': [{'line': 2.5, 'over': -250}]})
        held = f.shop_refusal(self.candidate('DraftKings', 3.5, -135), ctx, 'Chuba Hubbard')
        self.assertIn('FanDuel over 3.5 -115 beats DraftKings over 3.5 -135', held)
        self.assertIsNone(f.shop_refusal(self.candidate('FanDuel', 3.5, -115), ctx, 'Chuba Hubbard'))
        # An alternate at a lower number and a longer price is a different bet, not a better one.
        self.assertIsNone(f.shop_refusal(self.candidate('FanDuel', 2.5, -250), ctx, 'Chuba Hubbard'))
        # The under reads the other way: DraftKings' +105 is the better under.
        self.assertIsNone(f.shop_refusal(self.candidate('DraftKings', 3.5, 105, 'under'), ctx, 'Chuba Hubbard'))
        self.assertIn('DraftKings under 3.5 +105',
                      f.shop_refusal(self.candidate('FanDuel', 3.5, -110, 'under'), ctx, 'Chuba Hubbard'))

    def test_an_alternate_that_dominates_is_named_and_missing_books_pass(self):
        import football_reviewed_props as f
        ctx = self.ctx({'line': 4.5, 'over': -110, 'under': -110},
                       {'line': 5.5, 'over': 120, 'under': -150, 'alternates': [{'line': 4.5, 'over': -105}]})
        self.assertIn('FanDuel over 4.5 -105',
                      f.shop_refusal(self.candidate('DraftKings', 4.5, -110), ctx, 'Chuba Hubbard'))
        lone = self.ctx({'line': 4.5, 'over': -110, 'under': -110}, {})
        self.assertIsNone(f.shop_refusal(self.candidate('DraftKings', 4.5, -110), lone, 'Chuba Hubbard'))


class FanDuelSettlement(unittest.TestCase):
    def data(self, book='FanDuel'):
        play = dict(league='NBA', book=book, stat='pts', period='full_game', side='over', line=19.5,
                    retrievedAt='2026-12-01T19:00:00Z', kickoff='2026-12-02T04:10:00Z', eventId='1', athleteId='2', team='3')
        player = dict(id='2', team='3', dnp=False, stats={'pts': 8},
                      quarters={str(i): {'minutes': 6 if i < 3 else 0} for i in range(1, 5)})
        final = dict(league='NBA', seasonType=2, eventId='NBA-1', kickoff=play['kickoff'], retrievedAt='2026-12-02T07:00:00Z',
                     players=[player], quarterWorkloadEvidence={'status': 'reconciled'},
                     source='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=1')
        review = dict(checked=True, source='https://www.nba.com/news/injury', eventId='1', athleteId='2',
                      checkedAt='2026-12-02T07:30:00Z', status='injured', cause='injury',
                      gameEndedAt='2026-12-02T06:30:00Z', statementAt='2026-12-02T06:40:00Z',
                      statementSource='https://www.nba.com/team/news/injury')
        return play, final, review

    def test_fanduel_stands_once_he_plays_and_voids_if_he_never_does(self):
        now = datetime(2026, 12, 2, 8, tzinfo=timezone.utc)
        play, final, review = self.data()
        out = nba_prop_settlement.evaluate(play, final, now, review)
        self.assertEqual((out['state'], out['result'], out['actual']), ('settled', 'loss', 8))
        self.assertEqual(out['policy'], nba_prop_settlement.FANDUEL_VERSION)
        # DraftKings' early-exit rule still voids the same over there.
        self.assertEqual(nba_prop_settlement.evaluate(self.data('DraftKings')[0], final, now, review)['result'], 'void')
        final['players'][0]['dnp'] = True
        self.assertEqual(nba_prop_settlement.evaluate(play, final, now)['result'], 'void')
        final['players'][0].update(dnp=False, stats={'pts': 20})
        self.assertEqual(nba_prop_settlement.evaluate(play, final, now)['result'], 'win')
        # A FanDuel quote from before the rule was checked has no rule on file.
        early = dict(play, retrievedAt='2026-11-30T19:00:00Z')
        self.assertEqual(nba_prop_settlement.evaluate(early, final, now)['state'], 'held')

    def test_grade_accepts_fanduel_only_for_reviewed_straights(self):
        play, final, _ = self.data()
        sourced = dict(play, id='NBA-reviewed-1-2-pts-over-fd', direction='over', selectionMethod=n.METHOD, model=n.METHOD,
                       calibrated=False, rawChance=None, chance=None, season=2027, publishedAt='2026-12-01T19:30:00Z')
        final.update(season=2027)
        final['players'][0]['stats']['pts'] = 22
        now = datetime(2026, 12, 2, 8, tzinfo=timezone.utc)
        self.assertEqual(nba_prop_release.grade(sourced, final, now)['result'], 'win')
        modeled = dict(sourced, selectionMethod='model', model=nba_prop_release.probability.VERSION)
        self.assertIsNone(nba_prop_release.grade(modeled, final, now))


class PlusMoneyPauseTests(unittest.TestCase):
    """Owner, Dec 8: plus-money straights went 1-10 from Nov 29; only -101 or shorter posts."""

    def test_even_money_or_longer_is_refused(self):
        for odds in (100, -100, 102, 124, 250):
            self.assertIn('paused', line_shop.plus_money_refusal(odds))

    def test_minus_money_passes(self):
        for odds in (-101, -112, -150, -300, None):
            self.assertIsNone(line_shop.plus_money_refusal(odds))

    def test_every_straight_path_uses_the_pause(self):
        import run
        self.assertLess(run.CARD_PROP_PRICES[1], -100)
        root = Path(__file__).resolve().parent.parent / 'scripts'
        for name in ('football_reviewed_props.py', 'nba_reviewed_props.py'):
            self.assertIn('plus_money_refusal', (root / name).read_text())


if __name__ == '__main__':
    unittest.main()
