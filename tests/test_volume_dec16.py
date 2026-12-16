"""Owner, Dec 16: "yes do all of it" — the code holds that were stricter than the rulebook, and the record correction."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import gates
import ladder
import nba_fun_record
import nba_reviewed_props
import nba_trial
import pick_check
import receipts
import run
import staking

NOW = datetime(2026, 12, 17, 16, tzinfo=timezone.utc)


def stamp(at):
    return at.strftime('%Y-%m-%dT%H:%M:%SZ')


def nba_play(**change):
    game = dict(id='NBA-1', providerId='1', season=2027, seasonType='regular-season', kickoff='2026-12-18T00:00:00Z',
                status='scheduled', teams={'home': {'id': '1'}, 'away': {'id': '2'}})
    play = dict(id='NBA-reviewed-1-7-pts-over-dk', selectionMethod=nba_reviewed_props.METHOD, model=nba_reviewed_props.METHOD,
                league='NBA', season=2027, seasonType=2, eventId='NBA-1', game=game, kickoff=game['kickoff'],
                athleteId='7', team='1', player='Test Player', stat='pts', period='full_game', marketType='player',
                direction='over', line=15.5, odds=-110, oppositeOdds=-110, book='DraftKings',
                retrievedAt=stamp(NOW - timedelta(minutes=30)), rawChance=None, chance=None, calibrated=False,
                riskUnits=1, roleChecked=True, sideVerified=True, exactLineVerified=True,
                source='https://www.nba.com/team/news', reasons=['x'])
    play.update(change)
    staking.apply(play, NOW)
    return play


class NBAStraights(unittest.TestCase):
    """Item 3 and 7: two straights may share an NBA game; the same player never twice; never plus money."""

    def evaluate(self, offer, rows):
        with patch.object(nba_reviewed_props, 'refusal', return_value=None):
            return nba_trial.evaluate(offer, rows, NOW)

    def test_two_player_straights_may_share_a_game_but_not_a_player(self):
        first = dict(nba_play(), type='publish', id='old')
        other = nba_play(id='NBA-reviewed-1-8-reb-over-dk', athleteId='8', stat='reb')
        self.assertNotIn('one NBA pick per game', self.evaluate(other, [first]))
        self.assertEqual(self.evaluate(other, [first]), [])
        same = nba_play(id='NBA-reviewed-1-7-reb-over-dk', stat='reb')
        self.assertIn('one player once a day', self.evaluate(same, [first]))
        before = datetime(2026, 12, 10, 16, tzinfo=timezone.utc)
        self.assertFalse(nba_trial.same_game_straights(other, before), 'older days keep their rule in the audit')
        self.assertFalse(nba_trial.same_game_straights(dict(other, marketType='total'), NOW), 'team sides keep it')

    def test_plus_money_is_refused_on_every_nba_route(self):
        self.assertTrue(any('Plus-money' in p for p in self.evaluate(nba_play(odds=110, oppositeOdds=-130), [])))

    def test_preview_runs_admission_without_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp)
            with patch.object(nba_trial, 'evaluate', return_value=['one player once a day']):
                with self.assertRaisesRegex(ValueError, 'one player once a day'):
                    nba_trial.record_publish(nba_play(), NOW, root=store, dry_run=True)
            with patch.object(nba_trial, 'evaluate', return_value=[]), patch.object(staking, 'active', return_value=False):
                self.assertEqual(nba_trial.record_publish(nba_play(), NOW, root=store, dry_run=True), 0)
            self.assertEqual(list(store.glob('*.jsonl')), [])


class Wording(unittest.TestCase):
    """Item 2c: a team that has not filed is not a hold by itself."""

    def test_unfiled_team_reads_as_context_and_hard_holds_still_read_as_holds(self):
        self.assertEqual(pick_check.hold_words('Official team report not submitted or not found'),
                         'team not filed yet; not a hold unless the case depends on an unresolved teammate')
        self.assertEqual(pick_check.hold_words('Availability: Out'), 'hold: Availability: Out')


class StingyReason(unittest.TestCase):
    """Item 9: an over into a stingy defense needs a written stingyReason, which is recorded."""

    def setUp(self):
        stingy = patch.object(pick_check, 'stingy_defense', return_value={'average': 4.1, 'rank': 30, 'of': 32})
        stingy.start()
        self.addCleanup(stingy.stop)

    def test_refused_without_a_reason_and_passes_with_one(self):
        held = pick_check.stingy_over_refusal('NBA', '2', 'reb', 'over', NOW)
        self.assertIn('stingyReason', held)
        self.assertIsNone(pick_check.stingy_over_refusal('NBA', '2', 'reb', 'over', NOW, reason='Their starting center is out.'))
        self.assertIsNotNone(pick_check.stingy_over_refusal('NBA', '2', 'reb', 'over', NOW, reason='   '))
        self.assertIsNone(pick_check.stingy_over_refusal('NBA', '2', 'reb', 'under', NOW))

    def test_gate_records_the_reason(self):
        game = {'id': 'NFL-1', 'league': 'NFL', 'home': {'id': '1'}, 'away': {'id': '2'}}
        ctx = SimpleNamespace(now=NOW, first={}, games={'NFL-1': game}, player_team={'7': '1'}, root=ROOT)
        pick = {'id': 'p', 'athleteId': '7', 'gameIds': ['NFL-1'], 'market': 'rec', 'direction': 'over'}
        self.assertFalse(gates.stingy_over(pick, ctx).ok)
        decision = gates.stingy_over(dict(pick, stingyReason='Their top corner is out.'), ctx)
        self.assertTrue(decision.ok)
        self.assertIn('Their top corner is out.', decision.reason)

    def test_ticket_legs_carry_the_reason(self):
        import stored_ticket
        game = {'id': 'NFL-1', 'league': 'NFL', 'home': {'id': '1'}, 'away': {'id': '2'}}
        ctx = SimpleNamespace(root=ROOT)
        self.assertIn('stingyReason', stored_ticket.stingy_leg_refusal(1, game, '1', 'rec', 'over', ctx, NOW))
        self.assertIsNone(stored_ticket.stingy_leg_refusal(1, game, '1', 'rec', 'over', ctx, NOW, 'His slot shadow is out.'))
        self.assertEqual(stored_ticket.stingy_note({'stingyReason': ' x '}), {'stingyReason': 'x'})
        self.assertEqual(stored_ticket.stingy_note({}), {})


class ReviewedCollegeProps(unittest.TestCase):
    """Item 8: the model lane's CFB participation hold does not apply to a desk-reviewed CFB prop."""

    def test_desk_reviewed_cfb_props_skip_the_model_lane_hold(self):
        pick = {'selectionMethod': 'sourced-football-prop-v1', 'athleteId': '7', 'gameIds': ['CFB-1'], 'league': 'CFB'}
        self.assertIsNone(run.cfb_player_review_hold(pick, SimpleNamespace(games={}), NOW))
        import football_reviewed_props
        self.assertEqual(football_reviewed_props.QUOTE_HOLD, timedelta(hours=6))


class FootballShopping(unittest.TestCase):
    """Item 5: a clearly better quote at the other book is taken, at the same or an easier number, never plus money."""

    def ctx(self, dk, fd):
        books = {'draftkings': {'title': 'DraftKings', 'markets': {'rec': {'Chuba Hubbard': dk}}},
                 'fanduel': {'title': 'FanDuel', 'markets': {'rec': {'Chuba Hubbard': fd}}}}
        return SimpleNamespace(prop_odds={'NFL-1': {'books': books}})

    def switch(self, ctx, why='He gets the work with the starter out.'):
        import football_reviewed_props as f
        candidate = {'gameIds': ['NFL-1'], 'market': 'rec', 'direction': 'over', 'book': 'DraftKings', 'line': 3.5,
                     'odds': -135, 'athleteId': '7'}

        def priced(alt, ctx_, now, book):
            quote = ctx_.prop_odds['NFL-1']['books'][book.lower()]['markets']['rec']['Chuba Hubbard']
            rung = next((r for r in [quote, *(quote.get('alternates') or [])] if r['line'] == alt['line']), None)
            if not rung:
                return None
            alt.update(book=book, odds=rung['over'], quotedAt=stamp(NOW))
            return alt
        with patch.object(f, '_price_at', side_effect=priced):
            return f.switch_to_better(candidate, ctx, NOW, 'Chuba Hubbard', why)

    def test_switches_to_the_better_quote(self):
        same = self.switch(self.ctx({'line': 3.5, 'over': -135, 'under': 105}, {'line': 3.5, 'over': -115, 'under': -110}))
        self.assertEqual((same['book'], same['line'], same['odds']), ('FanDuel', 3.5, -115))
        easier = self.switch(self.ctx({'line': 3.5, 'over': -135, 'under': 105}, {'line': 2.5, 'over': -125, 'under': -105}))
        self.assertEqual((easier['book'], easier['line']), ('FanDuel', 2.5))

    def test_never_to_plus_money_a_harder_number_or_an_unnamed_number(self):
        self.assertIsNone(self.switch(self.ctx({'line': 3.5, 'over': -135, 'under': 105}, {'line': 3.5, 'over': 110, 'under': -140})))
        self.assertIsNone(self.switch(self.ctx({'line': 3.5, 'over': -135, 'under': 105}, {'line': 2.5, 'over': -125, 'under': -105}),
                                      why='He clears 3.5 catches with the starter out.'))
        self.assertIsNone(self.switch(self.ctx({'line': 3.5, 'over': -110, 'under': -110}, {'line': 3.5, 'over': -112, 'under': -108})))


class BetterPricesTaken(unittest.TestCase):
    """Item 5: a stored ticket leg at a better price than the spec named is taken; only a worse one is refused."""

    def test_game_leg_price_only_refuses_when_worse(self):
        import stored_ticket
        game = {'id': 'NFL-1', 'league': 'NFL', 'kickoff': stamp(NOW + timedelta(hours=5)),
                'home': {'id': '1'}, 'away': {'id': '2'}}
        ctx = SimpleNamespace(games={'NFL-1': game})
        quote = {'odds': -150, 'line': 0.0}
        leg = {'gameId': 'NFL-1', 'market': 'moneyline', 'team': '1', 'reason': 'Their starting quarterback is back.'}
        with patch.object(stored_ticket, 'price_game_leg', return_value=(dict(quote), None)):
            priced, held = stored_ticket.price_legs([dict(leg, odds=-160)], 'DraftKings', ctx, NOW)
            self.assertIsNone(held)
            self.assertEqual(priced[0]['odds'], -150)
            _, held = stored_ticket.price_legs([dict(leg, odds=-140)], 'DraftKings', ctx, NOW)
            self.assertIn('price moved from -140 to -150', held)


CORRECTED = 'NBA-2027-W0-ladder-1210-c6s1-dk'


class OwnerCorrection(unittest.TestCase):
    """Item 11: Tasting Menu course 1, corrected to a win (owner, Dec 16), appended once; the run closes cleanly."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        rows = [line for line in (ROOT / nba_fun_record.PATH).read_text().splitlines()
                if json.loads(line)['id'] == CORRECTED and 'correctedAt' not in json.loads(line)]  # the pre-correction history
        self.original = json.loads(rows[0])
        path = self.root / nba_fun_record.PATH
        path.parent.mkdir(parents=True)
        path.write_text('\n'.join(rows) + '\n')
        self.posts = [{'id': CORRECTED, 'kind': 'buffer:play',
                       'discord': {'state': 'sent', 'sentAt': self.original['publishedAt'], 'messageId': '123456789012345678',
                                   'attachmentState': 'attached', 'attachmentReceipt': 'https://cdn.discordapp.com/x'}}]

    def test_correction_is_appended_once_and_grades_with_the_ticket_code(self):
        path = self.root / nba_fun_record.PATH
        before = path.read_bytes()
        self.assertEqual(nba_fun_record.rows(self.root, NOW)[CORRECTED]['result'], 'loss')
        self.assertEqual(nba_fun_record.owner_corrections(self.root, self.posts, NOW), 1)
        self.assertEqual(nba_fun_record.owner_corrections(self.root, self.posts, NOW + timedelta(hours=1)), 0)
        self.assertTrue(path.read_bytes().startswith(before), 'append-only')
        latest = nba_fun_record.rows(self.root, NOW)[CORRECTED]
        self.assertEqual((latest['result'], latest['units'], latest['settlementLegActuals']), ('win', 1.0, [3, 11]))
        self.assertEqual(latest['correctedAt'], stamp(NOW))
        fix = latest['settlementCorrection']
        self.assertEqual((fix['approvedBy'], fix['approvedOn'], fix['previousResult'], fix['previousUnits']),
                         ('owner', '2026-12-16', 'loss', -2.0))
        self.assertTrue(fix['closesRun'])
        self.assertEqual(nba_fun_record.rows(self.root, NOW - timedelta(days=1))[CORRECTED]['result'], 'loss',
                         'the record as it stood before the correction is unchanged')
        self.assertEqual(nba_fun_record.owner_corrections(self.root, [], NOW + timedelta(hours=2)), 0,
                         'an undelivered ticket is never corrected')

    def rewrite_legs(self, change):
        """A copy of the stored ticket with its legs changed, in this temporary store only."""
        path = self.root / nba_fun_record.PATH
        out = []
        for line in path.read_text().splitlines():
            row = json.loads(line)
            if row.get('legs'):
                row['legs'] = [dict(leg, **change.get(i, {})) for i, leg in enumerate(row['legs'])]
            out.append(json.dumps(row))
        path.write_text('\n'.join(out) + '\n')

    def fix(self, **change):
        return {CORRECTED: dict(nba_fun_record.OWNER_CORRECTIONS[CORRECTED], **change)}

    def test_two_legs_in_one_game_are_both_graded(self):
        # Gemini review: a second leg in the same game must not overwrite the first leg's player in the final.
        self.rewrite_legs({1: {'gameId': 'NBA-401937109'}})
        self.assertEqual(nba_fun_record.owner_corrections(self.root, self.posts, NOW, self.fix()), 1)
        latest = nba_fun_record.rows(self.root, NOW)[CORRECTED]
        self.assertEqual((latest['result'], latest['settlementLegActuals']), ('win', [3, 11]))

    def test_an_actual_on_the_line_is_a_push_and_a_missing_actual_appends_nothing(self):
        self.rewrite_legs({0: {'line': 3.0}})
        self.assertEqual(nba_fun_record.owner_corrections(
            self.root, self.posts, NOW, self.fix(legActuals={'4277847': 11})), 0, 'a leg with no actual stays open')
        self.assertEqual(nba_fun_record.owner_corrections(self.root, self.posts, NOW, self.fix(sources=None)), 1)
        latest = nba_fun_record.rows(self.root, NOW)[CORRECTED]
        self.assertEqual(latest['settlementLegResults'][0], 'push')
        self.assertEqual(latest['result'], 'win')
        self.assertEqual(latest['settlementCorrection']['sources'], [])

    def test_a_ticket_without_legs_is_skipped(self):
        self.rewrite_legs({})
        path = self.root / nba_fun_record.PATH
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        path.write_text('\n'.join(json.dumps({k: v for k, v in r.items() if k != 'legs'}) for r in rows) + '\n')
        self.assertEqual(nba_fun_record.owner_corrections(self.root, self.posts, NOW), 0)

    def test_the_tasting_menu_closes_and_low_and_slow_carries_on(self):
        nba_fun_record.owner_corrections(self.root, self.posts, NOW)
        course = dict(nba_fun_record.rows(self.root, NOW)[CORRECTED], parlayType='ladder')
        cook = {'id': 'cook-1', 'parlayType': 'ladder', 'publishedAt': '2026-12-12T14:00:00Z', 'result': 'win',
                'ladder': {'run': 7, 'step': 1, 'stake': 50, 'payout': 64.29, 'nextStake': 64.29, 'banked': 0,
                           'bankedAfter': 0, 'fullRollover': True}}
        live = {'id': 'cook-2', 'parlayType': 'ladder', 'publishedAt': '2026-12-13T14:00:00Z',
                'ladder': {'run': 7, 'step': 2, 'stake': 64.29, 'payout': 80.86, 'fullRollover': True}}
        where = ladder.state({r['id']: r for r in (course, cook, live)}, {}, NOW)
        self.assertEqual((where['run'], where['step'], where['stake'], where['open']['id']), (7, 2, 64.29, 'cook-2'))
        self.assertEqual(where['climbs'], [{'run': 6, 'steps': 1, 'final': 75, 'banked': 0, 'id': CORRECTED, 'closed': True}])
        self.assertEqual((where['accounting']['wins'], where['accounting']['losses']), (2, 0))
        self.assertIsNone(ladder.low_slow_ended(where))
        head, body = receipts.ladder_result(course)
        self.assertIn('Correction: Christmas Tasting Menu course 1 (Amuse-bouche) won', head)
        self.assertNotIn('rides', head + body)


if __name__ == '__main__':
    unittest.main()


class ReviewFixes(unittest.TestCase):
    """Gemini's review of the Dec 16 change."""

    def evaluate(self, offer, rows):
        with patch.object(nba_reviewed_props, 'refusal', return_value=None):
            return nba_trial.evaluate(offer, rows, NOW)

    def test_a_player_prop_shares_a_game_with_a_team_pick_either_order_and_two_team_picks_do_not(self):
        player = nba_play()
        team = nba_play(id='NBA-team-1-spread', marketType='spread', athleteId=None, stat=None)
        self.assertTrue(nba_trial.same_game_straights(team, NOW, player))
        self.assertTrue(nba_trial.same_game_straights(player, NOW, team))
        self.assertFalse(nba_trial.same_game_straights(team, NOW, dict(team, id='other')))
        self.assertFalse(nba_trial.same_game_straights(player, datetime(2026, 12, 10, tzinfo=timezone.utc), team))
        self.assertNotIn('one NBA pick per game', self.evaluate(player, [dict(team, type='publish')]))
        self.assertNotIn('one NBA pick per game', self.evaluate(team, [dict(player, type='publish')]))

    def test_slash_splits_are_still_checked_and_words_are_not_months(self):
        import play_case
        self.assertEqual(play_case.stat_numbers('went 8/12 from deep, 7/10 at the line'), ['8', '12', '7', '10'])
        self.assertEqual(play_case.stat_numbers('a margin 12.5 and the market 9, a junior 5'), ['12.5', '9', '5'])
        self.assertEqual(play_case.stat_numbers('he may 12'), ['12'])
        self.assertEqual(play_case.stat_numbers('Dec 14, 12/14/2026, 2026-12-14, May 3, 14 December'), [])

    def test_an_unfiled_team_is_a_note_for_player_props_and_other_team_holds_still_hold(self):
        import nba_capture
        holds = {'1': nba_capture.NOT_FILED, '2': 'Official report player/roster identity needs verification'}
        self.assertEqual(nba_capture.player_team_holds(holds), {'2': holds['2']})
        self.assertEqual(nba_capture.player_team_holds({'1': nba_capture.NOT_FILED}), {})
        self.assertEqual(nba_capture.player_team_holds(None), {})

    def test_the_gate_names_the_written_reason_only_for_a_stingy_defense(self):
        game = {'id': 'NFL-1', 'league': 'NFL', 'home': {'id': '1'}, 'away': {'id': '2'}}
        ctx = SimpleNamespace(now=NOW, first={}, games={'NFL-1': game}, player_team={'7': '1'}, root=ROOT)
        pick = {'id': 'p', 'athleteId': '7', 'gameIds': ['NFL-1'], 'market': 'rec', 'direction': 'over',
                'stingyReason': '  Their top corner is out. '}
        with patch.object(pick_check, 'stingy_defense', return_value=None):
            decision = gates.stingy_over(pick, ctx)
        self.assertTrue(decision.ok)
        self.assertNotIn('written reason', decision.reason)
        with patch.object(pick_check, 'stingy_defense', return_value={'average': 4.1, 'rank': 30, 'of': 32}):
            decision = gates.stingy_over(pick, ctx)
        self.assertTrue(decision.ok)
        self.assertTrue(decision.reason.endswith(': Their top corner is out.'))
