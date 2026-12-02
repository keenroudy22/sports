import sys
import unittest
from xml.etree import ElementTree
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import buffer_post
import gates
import pick_card
import receipts
import ticket_card

GAMES = {'sun': {'id': 'sun', 'league': 'NFL', 'kickoff': '2026-09-27T17:00Z', 'home': {'short': 'Lions'}, 'away': {'short': 'Bills'}},     # Sun 1:00 PM ET
         'sun2': {'id': 'sun2', 'league': 'NFL', 'kickoff': '2026-09-27T20:25Z', 'home': {'short': 'Rams'}, 'away': {'short': 'Jets'}},
         'mon': {'id': 'mon', 'league': 'NFL', 'kickoff': '2026-09-29T00:15Z', 'home': {'short': 'Chiefs'}, 'away': {'short': 'Colts'}},   # Mon 8:15 PM ET
         'thu': {'id': 'thu', 'league': 'NFL', 'kickoff': '2026-09-25T00:15Z', 'home': {'short': 'Eagles'}, 'away': {'short': 'Giants'}}}  # Thu 8:15 PM ET


def pick(key, game, **over):
    base = {'id': f'NFL-2026-W4-{key}', 'title': f'{key} over 44.5', 'status': 'active', 'modelLean': True, 'favorite': False,
            'marketType': 'total', 'line': 44.5, 'direction': 'over', 'gameIds': [game], 'book': 'DraftKings', 'odds': -110,
            'projection': 48.0, 'publishedAt': '2026-09-20T12:00:00Z'}
    base.update(over)
    return base


def world():
    first = {p['id']: p for p in (
        pick('a', 'sun', title='Player Seven over 4.5 receptions', athleteId='7', market='rec', odds=100),
        pick('b', 'sun2', title='Jets at Rams over 44.5'),
        pick('c', 'sun', title='3-leg parlay', legs=[{'title': 'x'}, {'title': 'y'}, {'title': 'z'}], parlayType='longshot', riskUnits=0.25, odds=600),
        pick('quiet', 'sun', title='Not posted over 40.5'),
        pick('m', 'mon', title='Colts at Chiefs under 47.5', direction='under'),
        pick('t', 'thu', title='Giants at Eagles over 41.5'))}
    latest = {'NFL-2026-W4-a': {'result': 'win'}, 'NFL-2026-W4-b': {'result': 'loss'},
              'NFL-2026-W4-c': {'result': 'loss', 'actual': 'legs: win, loss, win'},
              'NFL-2026-W4-quiet': {'result': 'win'}, 'NFL-2026-W4-t': {'result': 'win'}}
    log = {'posts': [{'id': f'NFL-2026-W4-{k}', 'kind': 'buffer:play', 'sentAt': '2026-09-27T14:00:00Z'} for k in ('a', 'b', 'c', 'm', 't')]
           + [{'id': 'NFL-2026-W4-quiet', 'kind': 'buffer:play', 'cancelledAt': '2026-09-27T13:00:00Z'}]}
    return first, latest, log


MONDAY_MORNING = datetime(2026, 9, 28, 12, 30, tzinfo=timezone.utc)       # Mon 8:30 AM ET


class ReceiptTests(unittest.TestCase):
    def test_overlong_straight_recap_keeps_record_net_and_complete_card(self):
        day=datetime(2026,11,24).date();now=datetime(2026,11,25,12,tzinfo=timezone.utc)
        game=dict(GAMES['sun'],kickoff='2026-11-24T18:00Z')
        plays=[pick(str(i),'sun',posted=True,odds=100,riskUnits=1,publishedAt='2026-11-24T16:00Z') for i in range(5)]
        first={r['id']:r for r in plays};latest={r['id']:{'result':'win' if i<2 else 'loss'} for i,r in enumerate(plays)}
        with patch.object(receipts,'nba_daily_rows',return_value=[]), patch.object(receipts,'cbb_daily_rows',return_value=[]), patch.object(receipts,'fit_result_rows',return_value='🍳' * 136):
            recap=receipts.day_receipt(day,first,latest,{'sun':game},set(first),now,{'posts':[]})
        self.assertIn('2-3 on straights',recap['text'])
        self.assertIn('Straights -1.00u',recap['text'])
        self.assertIn('Full straight breakdown on the card.',recap['text'])
        self.assertLessEqual(receipts.x_post.tweet_length(recap['text']+'\n\n21+ only'),280)
        self.assertEqual(set(recap['pickIds']),set(first))
        self.assertEqual(len(recap['rows']),5)

    def test_straight_recap_and_gate_ignore_unsettled_fun_tickets(self):
        now = datetime(2026, 11, 24, 14, tzinfo=timezone.utc)
        day = (now - timedelta(days=1)).date()
        game = dict(GAMES['sun'], kickoff='2026-11-23T18:00Z')
        straight = pick('straight', 'sun', posted=True, odds=100, riskUnits=1,
                        publishedAt='2026-11-23T16:00Z')
        fun = dict(straight, id='fun', parlayType='longshot', legs=[{}, {}], riskUnits=.25)
        first = {row['id']: row for row in (straight, fun)}
        latest = {straight['id']: {'result': 'win'}}
        games = {'sun': game}
        log = {'posts': [dict(id=row['id'], kind='buffer:play', sentAt='2026-11-23T16:05Z')
                         for row in (straight, fun)]}
        with patch.object(receipts, 'nba_daily_rows', return_value=[]), \
                patch.object(receipts, 'cbb_daily_rows', return_value=[]):
            recap = receipts.day_receipt(day, first, latest, games, set(first), now, log)
            self.assertEqual(recap['pickIds'], [straight['id']])
            self.assertIn('Straights +1.00u', recap['text'])
            self.assertIn('ready but not delivered', receipts.prior_day_results_hold(first, latest, games, log, now))
            log['posts'].append({'id': recap['key'], 'resultPickIds': recap['pickIds'],
                                 'sentAt': '2026-11-24T13:00Z', 'tweetId': '2123456789012345678',
                                 'link': 'https://x.com/keenkooks/status/2123456789012345678',
                                 'discord': {'state': 'sent', 'sentAt': '2026-11-24T13:01Z',
                                             'messageId': '1571763542208675946'}})
            self.assertIsNone(receipts.prior_day_results_hold(first, latest, games, log, now))
            self.assertIn('waiting for the complete graded card',
                          receipts.prior_day_results_hold(first, {}, games, log, now))
        self.assertFalse(receipts.result_display.individual_final_suppressed(
            dict(fun, result='win'), game['kickoff']))
        self.assertTrue(receipts.result_display.individual_final_suppressed(
            dict(fun, result='loss'), game['kickoff']))

    def test_rebuilt_november_19_recap_uses_a_distinct_card_url(self):
        key = 'NFL-2026-11-19-prop-ticket-22d1525ad2ff09f4'
        game = dict(GAMES['sun'], kickoff='2026-11-20T01:15:00Z')
        day = gates.eastern_date(gates.when(game['kickoff']))
        played = pick('original', 'sun', id=key, title='4-leg parlay', posted=True,
                      legs=[{'title': 'X'}] * 4, parlayType='longshot', riskUnits=.25,
                      odds=540, publishedAt='2026-11-19T19:48:00Z')
        winner = pick('winner', 'sun', publishedAt='2026-11-19T19:00:00Z', posted=True, result='win')
        first = {key: played, winner['id']: winner}
        self.assertIsNone(receipts.day_receipt(day, first, {}, {'sun': game}, set(first)))
        post = receipts.day_receipt(day, first, {key: {'result': 'loss'}}, {'sun': game}, set(first))
        self.assertEqual(post['card'], 'receipt-day-2026-11-19-complete')
        self.assertEqual(set(post['pickIds']), set(first))

    def test_results_first_gate_requires_complete_x_and_discord_recap(self):
        games = {'g': {'id': 'g', 'league': 'CFB', 'kickoff': '2026-11-14T18:00:00Z',
                       'home': {'short': 'Home'}, 'away': {'short': 'Away'}}}
        play = pick('results-first', 'g', publishedAt='2026-11-14T12:00:00Z')
        first = {play['id']: play}
        latest = {play['id']: {'result': 'win'}}
        now = datetime(2026, 11, 15, 14, 0, tzinfo=timezone.utc)
        original = {'id': play['id'], 'kind': 'buffer:play',
                    'sentAt': '2026-11-14T13:00:00Z'}
        with patch.object(receipts, 'nba_daily_rows', return_value=[]):
            hold = receipts.prior_day_results_hold(
                first, latest, games, {'posts': [original]}, now)
            self.assertIn('ready but not delivered', hold)
            recap = {'id': 'receipt:day:2026-11-14', 'kind': 'buffer:receipt',
                     'resultPickIds': [play['id']], 'sentAt': '2026-11-15T13:00:00Z',
                     'tweetId': '2123456789012345678',
                     'discord': {'state': 'pending'}}
            book = {'posts': [original, recap]}
            self.assertIn('on x', receipts.prior_day_results_hold(
                first, latest, games, book, now, channel='x'))
            recap['link'] = 'https://x.com/keenkooks/status/2123456789012345679'
            self.assertIn('on x', receipts.prior_day_results_hold(
                first, latest, games, book, now, channel='x'))
            recap['link'] = 'https://x.com/keenkooks/status/2123456789012345678'
            self.assertIsNone(receipts.prior_day_results_hold(
                first, latest, games, book, now, channel='x'))
            self.assertIn('on all', receipts.prior_day_results_hold(
                first, latest, games, book, now, channel='all'))
            recap['discord'] = {'state': 'sent', 'sentAt': '2026-11-15T13:01:00Z'}
            self.assertIn('on all', receipts.prior_day_results_hold(
                first, latest, games, book, now, channel='all'))
            recap['discord']['messageId'] = '1571763542208675944'
            self.assertIsNone(receipts.prior_day_results_hold(
                first, latest, games, book, now, channel='all'))

    def test_results_first_gate_rejects_partial_recap_and_unsettled_card(self):
        games = {'g': {'id': 'g', 'league': 'CFB', 'kickoff': '2026-11-14T18:00:00Z',
                       'home': {'short': 'Home'}, 'away': {'short': 'Away'}}}
        play = pick('results-first-open', 'g', publishedAt='2026-11-14T12:00:00Z')
        first = {play['id']: play}
        now = datetime(2026, 11, 15, 14, 0, tzinfo=timezone.utc)
        original = {'id': play['id'], 'kind': 'buffer:play',
                    'sentAt': '2026-11-14T13:00:00Z'}
        recap = {'id': 'receipt:day:2026-11-14', 'kind': 'buffer:receipt',
                 'resultPickIds': ['some-other-play'], 'sentAt': '2026-11-15T13:00:00Z',
                 'tweetId': '2123456789012345678',
                 'discord': {'state': 'sent', 'sentAt': '2026-11-15T13:01:00Z'}}
        with patch.object(receipts, 'nba_daily_rows', return_value=[]):
            hold = receipts.prior_day_results_hold(
                first, {}, games, {'posts': [original, recap]}, now)
        self.assertIn('waiting for the complete graded card', hold)

    def test_long_leftovers_keep_losses_before_wins(self):
        rows = [pick(f'w{i}', 'sun', title=f'Long School Name Number {i} over 149.5 passing yards',
                     athleteId=str(i), market='pass_yds', result='win')
                for i in range(5)]
        rows += [pick('loss', 'sun', title='Long School Name Number Six under 149.5 passing yards',
                      athleteId='six', market='pass_yds', result='loss')]
        text = receipts.fit_result_rows(rows, 'Leftovers: Saturday: 5-1', '#CFB', GAMES)
        self.assertIn('❌ Long School Name Number Six', text)
        self.assertNotIn('✅ Long School Name Number 4', text)
        self.assertIn('wins, 0 losses on card', text)
        self.assertLessEqual(receipts.x_post.tweet_length(text), receipts.x_post.LIMIT)

    def test_accounting_keeps_assumed_prices_and_credits_separate(self):
        rows = [pick('a', 'sun', result='win'), pick('b', 'sun', result='loss', earlyExit=True),
                pick('c', 'sun', result='win', priceAssumed=True)]
        result = receipts.accounting(rows)
        self.assertEqual(result['captured'], '1-1')
        self.assertEqual(result['assumed'], '1-0')
        self.assertEqual(result['promotionalCredits'], 1)

    def test_only_plays_that_went_out_count(self):
        first, latest, log = world()
        log['posts'].append({'id': 'NFL-2026-W4-b', 'kind': 'buffer:play', 'sentAt': 'x', 'deletedAt': 'y'})
        self.assertEqual(receipts.served({'posts': log['posts'][:1]}), {'NFL-2026-W4-a'})
        self.assertNotIn('NFL-2026-W4-quiet', receipts.served(log), 'a cancelled post was never served')
        hand = {'posts': [{'id': 'CFB-2026-W3-hand', 'kind': 'pick', 'postedAt': '2026-09-19T12:30:00Z', 'tweetId': None}]}
        self.assertEqual(receipts.served(hand), {'CFB-2026-W3-hand'}, 'a play posted by hand went out')

    def test_cancelled_x_draft_still_counts_after_confirmed_discord_delivery(self):
        sent = {'id': 'NFL-delivered', 'kind': 'buffer:play', 'cancelledAt': '2026-11-19T20:05:05Z',
                'discord': {'state': 'sent', 'sentAt': '2026-11-19T19:49:58Z',
                            'messageId': '1573062814388723806'}}
        missing_receipt = dict(sent, id='NFL-unverified', discord={'state': 'sent', 'sentAt': '2026-11-19T19:49:58Z'})
        deleted = dict(sent, id='NFL-deleted', deletedAt='2026-11-19T20:06:00Z')
        self.assertEqual(receipts.served({'posts': [sent, missing_receipt, deleted]}), {'NFL-delivered'})

    def test_post_boundary_receipt_reconciles_to_only_released_plays(self):
        games = {
            'sat': {'id': 'sat', 'league': 'CFB', 'kickoff': '2026-10-10T23:30:00Z',
                    'home': {'short': 'UTEP'}, 'away': {'short': 'Nevada'}}
        }
        common = {'gameIds': ['sat'], 'publishedAt': '2026-10-10T12:00:00Z', 'marketType': 'total',
                  'direction': 'under', 'line': 49.5, 'book': 'FanDuel', 'odds': -110}
        first = {
            'posted-win': {**common, 'id': 'posted-win', 'title': 'Posted win under 49.5'},
            'posted-loss': {**common, 'id': 'posted-loss', 'title': 'Posted loss under 49.5'},
            'never-one': {**common, 'id': 'never-one', 'title': 'Never posted one under 49.5'},
            'never-two': {**common, 'id': 'never-two', 'title': 'Never posted two under 49.5'},
        }
        latest = {key: {'result': result} for key, result in (
            ('posted-win', 'win'), ('posted-loss', 'loss'), ('never-one', 'loss'), ('never-two', 'loss'))}
        log = {'posts': [
            {'id': 'posted-win', 'kind': 'buffer:play', 'sentAt': '2026-10-10T13:30:00Z'},
            {'id': 'posted-loss', 'kind': 'buffer:play',
             'discord': {'state': 'sent', 'sentAt': '2026-10-10T13:20:00Z'}},
        ]}
        now = datetime(2026, 10, 11, 15, 0, tzinfo=timezone.utc)
        found = receipts.ready(first, latest, games, log, now)
        self.assertEqual(len(found), 1)
        receipt = found[0]
        self.assertEqual(receipt['title'], '1-1')
        self.assertEqual(len(receipt['rows']), 2)
        self.assertTrue(receipt['text'].startswith("Late, but here's Saturday.\n\nSaturday: 1-1."))
        self.assertNotIn('Never posted', receipt['text'])
        self.assertEqual(receipts.guard(receipt), [], 'the approved late-results opener must not block recovery')

    def test_one_record_counts_every_published_play_whether_or_not_it_went_out(self):
        first, _, _ = world()
        first['NFL-2026-W1-leg'] = pick('leg', 'sun', historicalImport=True, odds=None)
        first['NFL-2026-W1-priced'] = pick('priced', 'sun', historicalImport=True)
        ids = receipts.counted(first)
        self.assertIn('NFL-2026-W4-quiet', ids, 'pulled before its post went out: still in the record, graded as posted')
        self.assertNotIn('NFL-2026-W1-leg', ids, 'the Week 1 legs imported without a price are kept apart')
        self.assertIn('NFL-2026-W1-priced', ids)
        self.assertIn('NFL-2026-W1-leg', receipts.counted(first, {'NFL-2026-W1-leg': {'odds': -115, 'priceAssumed': True}}),
                      'a Week 1 line a later report priced (assumed -115) counts')

    def test_a_receipt_names_the_play_as_its_post_did(self):
        game = {'id': 'g', 'league': 'CFB', 'kickoff': '2026-09-26T22:30Z',
                'away': {'id': '2117', 'short': 'C Michigan', 'abbreviation': 'CMU', 'school': 'Central Michigan'},
                'home': {'id': '2390', 'short': 'Miami', 'abbreviation': 'MIA', 'school': 'Miami'}}
        play = {'id': 'CFB-2026-W4-cmu-mia-under-54-br', 'title': 'C Michigan at Miami under 54', 'marketType': 'total', 'gameIds': ['g']}
        self.assertEqual(receipts.label(play, {'g': game}), 'Central Michigan/Miami (FL) under 54')

    def test_the_morning_after_lists_every_play_with_its_result_and_the_smaller_fun_stake(self):
        first, latest, log = world()
        found = receipts.ready(first, latest, GAMES, log, MONDAY_MORNING)
        self.assertEqual([r['key'] for r in found], ['receipt:day:2026-09-27'])
        sunday = found[0]
        self.assertEqual(sunday['text'], 'Sunday: 2-1.\n'
                                         '✅ Player Seven over 4.5 catches\n❌ Jets/Rams over 44.5\n✅ Bills/Lions over 40.5\n'
                                         '❌ 3-leg parlay · 0.25u · 2/3 legs hit · missed by one leg\n\n#NFL',
                         'the record is the straight plays; the fun parlay is listed but not counted in it')
        self.assertEqual(sunday['due'].astimezone(gates.EASTERN).strftime('%a %H:%M'), 'Mon 09:00')
        self.assertEqual(sunday['card'], 'receipt-day-2026-09-27')
        self.assertEqual(receipts.guard(sunday), [])

    def test_earlier_daily_recap_is_prospective_and_weekly_is_unchanged(self):
        from datetime import date
        self.assertEqual(receipts.daily_morning(date(2026,11,8)).astimezone(gates.EASTERN).hour,9)
        self.assertEqual(receipts.daily_morning(date(2026,11,9)).astimezone(gates.EASTERN).hour,8)
        self.assertEqual(receipts.morning(date(2026,11,11)).astimezone(gates.EASTERN).hour,9)

    def test_not_until_every_served_play_is_settled_and_not_after_the_evening(self):
        first, latest, log = world()
        del latest['NFL-2026-W4-b']
        self.assertEqual(receipts.ready(first, latest, GAMES, log, MONDAY_MORNING), [], 'one play still open')
        first, latest, log = world()
        late = datetime(2026, 9, 29, 0, 30, tzinfo=timezone.utc)              # Mon 8:30 PM ET
        self.assertEqual(receipts.ready(first, latest, GAMES, log, late), [], 'too late to be yesterday')

    def test_wednesday_adds_the_week_by_kind(self):
        first, latest, log = world()
        latest['NFL-2026-W4-m'] = {'result': 'push'}
        wednesday = datetime(2026, 9, 30, 12, 30, tzinfo=timezone.utc)        # Wed 8:30 AM ET
        found = {r['key']: r for r in receipts.ready(first, latest, GAMES, log, wednesday)}
        self.assertEqual(sorted(found), ['receipt:week:2026-09-29'])
        week = found['receipt:week:2026-09-29']
        self.assertEqual(week['text'], 'The week (Sep 23 to Sep 29): 3-1-1\n'
                                   'Player props 1-0\nGame lines 2-1-1\nFun parlays 0-1 · 0.25u\n\n#NFL')
        self.assertEqual(week['due'].astimezone(gates.EASTERN).strftime('%a %H:%M'), 'Wed 09:00')
        self.assertEqual(week['when'], 'Sep 23 to Sep 29')

    def test_recent_receipt_cards_survive_after_the_posting_window(self):
        first, latest, log = world()
        latest['NFL-2026-W4-m'] = {'result': 'push'}
        wednesday = datetime(2026, 9, 30, 20, 30, tzinfo=timezone.utc)
        cards = {r['card'] for r in receipts.card_history(first, latest, GAMES, wednesday)}
        self.assertIn('receipt-day-2026-09-27', cards)
        self.assertIn('receipt-week-2026-09-29', cards)

    def test_weekly_social_pause_preserves_daily_receipts_and_weekly_cards(self):
        wednesday = datetime(2026, 12, 2, 14, tzinfo=timezone.utc)
        day = {'key': 'receipt:day:2026-12-01', 'stale': wednesday + timedelta(hours=1)}
        week = {'key': 'receipt:week:2026-12-01', 'stale': wednesday + timedelta(hours=1)}
        with (patch.object(receipts, 'day_receipt', side_effect=[None, day]),
              patch.object(receipts, 'week_receipt', return_value=week) as build_week,
              patch('daily_straight_card.link_final', side_effect=lambda row, *_: row)):
            self.assertEqual(receipts.ready({}, {}, {}, {}, wednesday), [day])
            build_week.assert_not_called()
        with (patch.object(receipts, 'day_receipt', return_value=None),
              patch.object(receipts, 'week_receipt', return_value=week),
              patch('daily_straight_card.link_final', side_effect=lambda row, *_: row)):
            self.assertEqual(receipts.card_history({}, {}, {}, wednesday, days=0, log_book={}), [week])

    def test_retained_receipt_keeps_the_season_record_from_its_due_time(self):
        first = {
            'early': pick('early', 'sun', publishedAt='2026-09-27T12:00:00Z'),
            'late': pick('late', 'sun', publishedAt='2026-09-27T12:05:00Z'),
        }
        latest = {
            'early': {'result': 'win', 'settledAt': '2026-09-28T12:30:00Z'},
            'late': {'result': 'loss', 'settledAt': '2026-09-28T14:00:00Z'},
        }
        receipt = receipts.day_receipt(datetime(2026, 9, 27).date(), first, latest, GAMES,
                                       set(first), datetime(2026, 10, 6, tzinfo=timezone.utc))
        self.assertEqual(receipt['season'], '1–0', 'a later rebuild cannot advance the retained season headline')

    def test_the_receipt_card_is_the_same_frame(self):
        first, latest, log = world()
        card = pick_card.receipt_svg(receipts.ready(first, latest, GAMES, log, MONDAY_MORNING)[0], avatar='data:image/png;base64,AAAA')
        for needle in ('FINAL REPORT', 'KOOK’N', 'FINAL', 'Sunday, Sep 27', '>2-1<', '>W<', '>L<',
                       'Player Seven over 4.5 catches', 'missed by one leg', 'FUN TICKETS · 0.25U',
                       'clip-path="url(#receiptChef)"', 'KOOK’N RESULTS', 'keenkooks.com'):
            self.assertIn(needle, card, needle)
        self.assertNotIn('Confidence', card)

    def test_a_protected_injury_void_is_not_called_a_missed_leg(self):
        ticket = pick('protected', 'sun', parlayType='easyProps', result='win', riskUnits=0.25,
                      actual='legs: win, void, win', odds=255)
        detail = receipts.result_detail(ticket)
        self.assertEqual(detail, '0.25u · 2/2 live legs hit · 1 leg voided')
        self.assertNotIn('missed', detail)

    def test_a_verified_in_game_injury_is_named_on_the_final_receipt(self):
        straight = pick('hurt', 'sun', result='loss', actual='Player Seven: 12 receiving yards',
                        injuryPlayers=['Player Seven'])
        self.assertEqual(receipts.result_detail(straight),
                         'Final: Player Seven: 12 receiving yards · left hurt')
        ticket = pick('hurt-parlay', 'sun', parlayType='easyProps', result='loss', riskUnits=0.25,
                      actual='legs: win, loss, win', injuryPlayers=['Player Seven'])
        self.assertEqual(receipts.result_detail(ticket),
                         'Player Seven left hurt · 0.25u · 2/3 legs hit · missed by one leg')
        card = pick_card.receipt_svg({'title': '0-1', 'when': 'Sunday, Sep 27', 'label': 'YESTERDAY\'S PLATES',
                                      'rows': [('loss', 'Player Seven over 49.5 receiving yards',
                                                receipts.result_detail(straight))]}, avatar='')
        self.assertIn('Final: Player Seven: 12 receiving yards · left hurt', card)

    def test_a_receipt_keeps_a_long_game_total_readable(self):
        receipt = {'title': '5-5', 'when': 'Saturday, Sep 26', 'label': 'YESTERDAY\'S PLATES',
                   'rows': [('loss', 'Central Michigan/Miami (FL) under 53.5')]}
        card = pick_card.receipt_svg(receipt, avatar='')
        self.assertIn('Central Michigan/Miami (FL) under 53.5', card)
        self.assertNotIn('under 53…', card)
        self.assertIn('font-size="22"', card, 'long rows shrink before they are shortened')

    def test_the_early_sheet_then_receipt_go_out_ahead_of_the_mornings_plays(self):
        first, latest, log = world()
        noon = {'noon': {'id': 'noon', 'league': 'NFL', 'kickoff': '2026-09-28T16:00Z', 'home': {'short': 'A'}, 'away': {'short': 'B'}}}
        first['NFL-2026-W4-n'] = pick('n', 'noon', title='B at A over 40.5')
        log['posts'] = [e for e in log['posts'] if e['id'] != 'NFL-2026-W4-m']         # tonight's play has not gone out yet
        plans = buffer_post.plan(first, latest, dict(GAMES, **noon), MONDAY_MORNING, log)
        got = [(p[0], p[1], p[3].astimezone(gates.EASTERN).strftime('%H:%M'), p[4]) for p in plans]
        self.assertEqual(got[0][0:2], ('sheet:NFL:2026-09-28', 'sheet'))
        self.assertLess(got[0][2], '09:00', 'the saveable sheet is useful before the morning receipt')
        self.assertEqual(got[1], ('receipt:day:2026-09-27', 'receipt', '09:01', 'receipt-day-2026-09-27'))
        self.assertNotIn('Today:', plans[1][2])
        self.assertTrue(plans[1][2].startswith('Sunday: 2-1.\n✅ Player Seven'), plans[1][2])
        self.assertEqual(plans[1][2].count('Player Seven'), 1, 'each play once')
        self.assertEqual(got[2][:3], ('NFL-2026-W4-n', 'play', '09:31'), 'the first play follows the receipt')
        self.assertEqual(got[3][:2], ('NFL-2026-W4-m', 'play'), 'night games join the same morning batch')
        self.assertTrue('09:41' <= got[3][2] < '09:50', got[3][2])
        log['posts'].append({'id': 'receipt:day:2026-09-27', 'kind': 'buffer:receipt'})
        again = [p[0] for p in buffer_post.plan(first, latest, dict(GAMES, **noon), MONDAY_MORNING, log)]
        self.assertFalse([k for k in again if k.startswith(('receipt:', 'menu:'))], 'neither goes out again on its own')
        alone = [p[:2] for p in buffer_post.plan(first, latest, dict(GAMES, **noon), MONDAY_MORNING, log)]
        self.assertFalse(any(kind == 'menu' for _, kind in alone), 'no standalone menu remains')


class CashedTests(unittest.TestCase):
    """A win that went out on X gets its own post as it settles, quoting the original; losses wait for the receipt."""
    SUNDAY_EVENING = datetime(2026, 9, 27, 22, 0, tzinfo=timezone.utc)          # Sun 6:00 PM ET

    def world(self):
        first, latest, log = world()
        latest['NFL-2026-W4-a'] = {'result': 'win', 'actualValue': 5, 'settledAt': '2026-09-27T21:30:00Z'}
        latest['NFL-2026-W4-b'] = {'result': 'loss', 'actualValue': 43, 'actual': 'Jets 20, Rams 23',
                                  'settledAt': '2026-09-27T21:30:00Z'}
        latest['NFL-2026-W4-c'] = {'result': 'win', 'settledAt': '2026-09-27T21:30:00Z'}
        for entry in log['posts']:
            entry['tweetId'] = f"20{entry['id'][-1]}"
        return first, latest, log

    def test_football_straight_finals_use_selected_side_spread_and_quote_neutral_outcomes(self):
        import discord_post
        import desk_health
        import run
        now = self.SUNDAY_EVENING
        for direction, line, home, away, expected, distance in (
            ('home', -10, 34, 20, 'win', 4), ('home', -10, 26, 20, 'loss', 4),
            ('home', -10, 30, 20, 'push', 0), ('away', 7, 21, 17, 'win', 3),
            ('away', 7, 30, 20, 'loss', 3)):
            with self.subTest(direction=direction, line=line, home=home, away=away):
                game = dict(GAMES['sun'], home={'short':'Lions','abbreviation':'DET','score':home},
                            away={'short':'Bills','abbreviation':'BUF','score':away})
                team = game[direction]['short']
                original = pick('spread','sun',league='NFL',title=f'{team} {line:+d}',line=line,
                                marketType='spread',direction=direction)
                key = original['id']
                result, actual, value = run.grade_game_pick(original, game)
                self.assertEqual(result, expected)
                row = dict(original,result=result,actual=actual,actualValue=value,settledAt=gates.stamp(now))
                post = dict(id=key,kind='buffer:play',sentAt='2026-09-27T12:00:00Z',
                            tweetId='123456789012',discord={'state':'sent','sentAt':'2026-09-27T12:00:00Z',
                                                           'messageId':'123456789012'})
                log = {'posts':[post]}
                [plan] = receipts.cashed({key:original},{key:row},{'sun':game},log,now)
                [card] = receipts.result_cards({key:original},{key:row},{'sun':game},now,log)
                self.assertEqual(plan['card'],card['card'])
                self.assertEqual(buffer_post.quote_tweet_id(log,plan['key']),post['tweetId'])
                self.assertIn(actual,plan['text'])
                art = ticket_card.straight_final_svg(row,game,art={},fetch=lambda _: str(Path(__file__).resolve().parents[1]/'site/kookn-mark.png'))
                if result == 'push':
                    self.assertIn('PUSH',plan['text'])
                    self.assertIn('PUSH',art)
                    self.assertIn('+0.00u',art)
                    self.assertNotIn('BURNT',art)
                    self.assertEqual(discord_post.queue_results(log,{key:original},{key:row},{'sun':game},now),1)
                    self.assertEqual(post['discord']['result']['cardKey'],plan['card'])
                    self.assertEqual(desk_health.result_timeliness({'picks':[dict(row,posted=True)]},
                                     log['posts'],now,individual_only=True)['missing'],1)
                else:
                    expected_detail = f"{'cleared' if result=='win' else 'missed'} by {distance}"
                    self.assertIn(expected_detail,plan['text'])
                    self.assertIn(expected_detail,ticket_card.final_detail(row))
                    self.assertIn(expected_detail.upper(),art)

    def test_explicit_football_void_can_quote_a_result_without_inventing_a_stat(self):
        now = self.SUNDAY_EVENING
        row = pick('void','sun',league='CFB',title='Player Over 44.5',athleteId='333',market='rushYds',
                   result='void',actual='Did not play',settledAt=gates.stamp(now))
        key = row['id']
        post = dict(id=key,kind='buffer:play',sentAt='2026-09-27T12:00:00Z',tweetId='123456789012')
        log = {'posts':[post]}
        [plan] = receipts.cashed({key:row},{},GAMES,log,now)
        [card] = receipts.result_cards({key:row},{},GAMES,now,log)
        self.assertIn('Did not play',plan['text'])
        self.assertEqual(plan['card'],card['card'])
        game = dict(GAMES['sun'], home={'short':'Lions','abbreviation':'DET'})
        art = ticket_card.straight_final_svg(row,game,art={},player_side='home',
                    fetch=lambda _: str(Path(__file__).resolve().parents[1]/'site/kookn-mark.png'))
        self.assertIn('VOID',art)
        self.assertIn('STAKE RETURNED',art)
        self.assertNotIn('MISSED BY',art)

    def test_cashed_ticket_names_every_leg_for_search(self):
        # Owner, Dec 1: people search players and teams on X; the card's names are invisible to search.
        first, latest, log = self.world()
        key = 'NFL-2026-W4-c'
        first[key] = dict(first[key], legs=[{'title': 'Bucky Irving 60+ rush yds'}, {'title': 'Chuba Hubbard 50+ rush yds'},
                                            {'title': 'Darren Waller 15+ rec yds'}])
        latest[key] = dict(latest[key], settlementLegResults=['win', 'win', 'void'])
        posts = {p['key']: p for p in receipts.cashed(first, latest, GAMES, log, self.SUNDAY_EVENING)}
        text = posts[f'cashed:{key}']['text']
        self.assertTrue(text.startswith('✅ +600 3-leg parlay cashed (DraftKings)\nBucky Irving 60+ rush yds\n'))
        self.assertIn('Chuba Hubbard 50+ rush yds', text)
        self.assertIn('➖ Darren Waller 15+ rec yds', text)
        self.assertLessEqual(receipts.x_post.tweet_length(text + '\n\n21+ only'), receipts.x_post.LIMIT)
        # A leg without a saved title, or a list too long for X, leaves the names on the card only.
        first[key]['legs'][1] = {}
        self.assertEqual(receipts.cashed_legs(dict(first[key], **latest[key]), 'head'), '')
        long = dict(first[key], legs=[{'title': f'Player Number {i} over 99.5 receiving yards'} for i in range(9)])
        self.assertEqual(receipts.cashed_legs(long, 'head'), '')

    def test_straight_recap_names_every_play_when_it_fits(self):
        day=datetime(2026,11,24).date();now=datetime(2026,11,25,12,tzinfo=timezone.utc)
        game=dict(GAMES['sun'],kickoff='2026-11-24T18:00Z')
        names=['Bucky Irving over 59.5 rush yds','Chuba Hubbard over 49.5 rush yds','Bryce Young over 179.5 pass yds',
               'Darren Waller over 14.5 rec yds','Dyson Daniels over 7.5 rebounds']
        plays=[pick(str(i),'sun',title=n,marketType='player',athleteId=str(i),market='rushYds',posted=True,odds=100,riskUnits=1,publishedAt='2026-11-24T16:00Z') for i,n in enumerate(names)]
        first={r['id']:r for r in plays};latest={r['id']:{'result':'loss' if i==3 else 'win'} for i,r in enumerate(plays)}
        with patch.object(receipts,'nba_daily_rows',return_value=[]), patch.object(receipts,'cbb_daily_rows',return_value=[]):
            recap=receipts.day_receipt(day,first,latest,{'sun':game},set(first),now,{'posts':[]})
        text=recap['text']
        self.assertTrue(text.startswith('Tuesday recap 🍳 4-1 on straights\n'))
        self.assertIn('❌ Darren Waller over 14.5 rec yds',text)
        for n in names:
            self.assertIn(n.split(' over ')[0],text)
        self.assertIn('Straights +3.00u',text)
        self.assertNotIn('Full straight breakdown',text)
        self.assertLessEqual(receipts.x_post.tweet_length(text+'\n\n21+ only'),280)

    def test_recaps_are_dated_and_carry_the_running_record_win_or_lose(self):
        # Owner, Dec 2: put dates on recaps and show how the straights are doing.
        import ticket_card
        def world(results_by_day):
            first, latest, games = {}, {}, {}
            for day, results in results_by_day.items():
                games[day] = dict(GAMES['sun'], id=day, kickoff=f'{day}T18:00Z')
                for i, result in enumerate(results):
                    row = pick(f'{day}-{i}', day, title=f'Player {i} over 59.5 rush yds', marketType='player', athleteId=str(i),
                               market='rushYds', posted=True, odds=100, riskUnits=1, publishedAt=f'{day}T15:00Z')
                    first[row['id']], latest[row['id']] = row, {'result': result}
            return first, latest, games
        def recap(day, first, latest, games):
            with patch.object(receipts, 'nba_daily_rows', return_value=[]), \
                    patch.object(receipts, 'cbb_daily_rows', return_value=[]):
                return receipts.day_receipt(day, first, latest, games, set(first),
                                            datetime(2026, 12, 4, 11, tzinfo=timezone.utc), {'posts': []})
        # Nov 28 is before the running record starts; Dec 3 is after the recap's own day.
        plays = world({'2026-11-28': ['loss'] * 3, '2026-11-29': ['win', 'win', 'loss'], '2026-12-02': ['win', 'win', 'loss'],
                       '2026-12-03': ['loss']})
        up = recap(datetime(2026, 12, 2).date(), *plays)
        self.assertTrue(up['text'].startswith('Wed Dec 2 recap 🍳 2-1 on straights (+1.00u)\n'))
        self.assertTrue(up['text'].endswith('\n\nSince Nov 29: 4-2 (+2.00u)'))
        self.assertEqual(up['running'], {'since': 'Nov 29', 'record': '4-2', 'units': 2.0})
        self.assertLessEqual(receipts.x_post.tweet_length(up['text'] + '\n\n21+ only'), 280)
        rows = [dict(plays[0][key], **plays[1][key]) for key in up['pickIds']]
        svg = ticket_card.daily_result_svg(rows, '2026-12-02', up['running'])
        for words in ('WED, DEC 2', 'SINCE NOV 29', '4-2', '+2.00u', 'NET +1.00u'):
            self.assertIn(words, svg)
        # A losing stretch prints the same way.
        down = recap(datetime(2026, 12, 2).date(), *world({'2026-11-29': ['loss', 'loss'], '2026-12-02': ['loss']}))
        self.assertIn('Since Nov 29: 0-3 (-3.00u)', down['text'])
        # Recaps already posted keep their words and art.
        old = recap(datetime(2026, 11, 29).date(), *plays)
        self.assertTrue(old['text'].startswith('Sunday recap 🍳 2-1 on straights\n'))
        self.assertNotIn('running', old)
        self.assertNotIn('SINCE', ticket_card.daily_result_svg(rows, '2026-11-29', old.get('running')))

    def test_the_graphic_and_the_post_round_a_half_hundredth_the_same_way(self):
        # Dec 1 went out as +3.38u in the post and +3.39u on the card: the same plays added in another order.
        units = [-1, -1, -1, -1, 0.575, 1.7]
        self.assertNotEqual(round(sum(units), 2), round(sum(reversed(units)), 2))
        rows = [{'result': 'win' if u > 0 else 'loss', 'odds': 100, 'units': u} for u in units]
        self.assertEqual(receipts.x_post.summarize(rows), receipts.x_post.summarize(rows[::-1]))

    def test_running_record_reads_basketball_across_its_days(self):
        play = {'id': 'NBA-reviewed-1', 'marketType': 'player', 'kickoff': '2026-12-01T01:00:00Z',
                'publishedAt': '2026-11-30T15:00:00Z', 'result': 'win', 'settledAt': '2026-12-01T05:00:00Z', 'stat': 'pts',
                'player': 'A B', 'direction': 'over', 'line': 9.5, 'odds': 100, 'riskUnits': 1}
        log = {'posts': [{'id': play['id'], 'kind': 'buffer:nba-trial', 'nbaPick': True, 'sentAt': '2026-11-30T16:00:00Z'}]}
        now = datetime(2026, 12, 3, 12, tzinfo=timezone.utc)
        nov29, nov30, dec2 = (datetime(2026, m, d).date() for m, d in ((11, 29), (11, 30), (12, 2)))
        with patch('nba_trial_runtime.public_rows', return_value=[play]):
            self.assertEqual(len(receipts.nba_daily_rows(nov30, now, log)), 1)
            self.assertEqual(receipts.nba_daily_rows(dec2, now, log), [])
            self.assertEqual(len(receipts.nba_daily_rows(dec2, now, log, start=nov29)), 1)

    def test_a_win_that_went_out_is_cashed_with_its_post_quoted(self):
        first, latest, log = self.world()
        posts = {p['key']: p for p in receipts.cashed(first, latest, GAMES, log, self.SUNDAY_EVENING)}
        self.assertEqual(sorted(posts), ['burnt:NFL-2026-W4-b', 'cashed:NFL-2026-W4-a', 'cashed:NFL-2026-W4-c'])
        self.assertEqual(posts['cashed:NFL-2026-W4-a']['text'],
                         '✅ Player Seven over 4.5 catches.\n#NFL')
        self.assertTrue(posts['cashed:NFL-2026-W4-c']['text'].startswith('✅ +600 3-leg parlay cashed (DraftKings)\n'))
        self.assertEqual(posts['cashed:NFL-2026-W4-a']['card'], 'cooked-NFL-2026-W4-a')
        self.assertEqual(posts['burnt:NFL-2026-W4-b']['card'], 'burnt-NFL-2026-W4-b')
        self.assertIn('missed by 1.5', posts['burnt:NFL-2026-W4-b']['text'])
        self.assertEqual(receipts.guard(posts['cashed:NFL-2026-W4-a']), [])
        log['posts'][0]['featured'] = True
        self.assertTrue(receipts.cashed(first, latest, GAMES, log, self.SUNDAY_EVENING)[0]['text'].startswith('✅ Player Seven'))

    def test_graded_fun_loss_uses_the_same_final_key_for_art_and_native_quote(self):
        import pick_card
        first, latest, log = self.world()
        key = 'NFL-2026-W4-c'
        latest[key].update(result='loss', actual='legs: win, loss, win')
        original = next(entry for entry in log['posts'] if entry['id'] == key)
        original['sentAt'] = '2026-09-27T17:00:00Z'
        original['tweetId'] = '1234567890123456789'
        [card] = [r for r in receipts.result_cards(first, latest, GAMES, self.SUNDAY_EVENING, log)
                  if r['pick']['id'] == key]
        [plan] = [p for p in receipts.cashed(first, latest, GAMES, log, self.SUNDAY_EVENING)
                  if p['key'] == f'burnt:{key}']
        self.assertEqual(plan['card'], card['card'])
        self.assertTrue(card['card'].endswith('-ticket'))
        self.assertEqual(buffer_post.quote_tweet_id(log, plan['key']), original['tweetId'])
        self.assertIn('2/3 legs hit', plan['text'])
        self.assertEqual(receipts.guard(plan), [])
        svg = ticket_card.fun_final_svg(card['pick'])
        self.assertIn('data-kookn-theme="ticket"', svg)
        self.assertIn('TICKET LOST', svg)
        visible_text = ' '.join(node.text or '' for node in ElementTree.fromstring(svg).iter()
                                if node.tag.endswith('}text'))
        self.assertIn('2/3 legs hit', visible_text)
        self.assertIn('-0.25u', svg)
        log['posts'].append({'id': plan['key'], 'cardKey': f'burnt-{key}',
                             'sentAt': '2026-09-27T21:00:00Z'})
        [preserved] = [r for r in receipts.result_cards(first, latest, GAMES, self.SUNDAY_EVENING, log)
                       if r['pick']['id'] == key]
        self.assertEqual(preserved['card'], f'burnt-{key}')
        latest[key]['actual'] = 'legs: win, loss, unknown'
        self.assertFalse(receipts.has_fun_final(dict(first[key], **latest[key])))

    def test_total_final_preserves_a_double_digit_half_point_margin(self):
        first, latest, log = self.world()
        key = 'NFL-2026-W4-b'
        first[key].update(line=59.5, marketType='total', direction='over')
        posts = {p['key']: p for p in receipts.cashed(first, latest, GAMES, log, self.SUNDAY_EVENING)}
        self.assertIn('missed by 16.5', posts[f'burnt:{key}']['text'])

    def test_not_overnight_not_late_and_not_a_play_that_never_went_out(self):
        first, latest, log = self.world()
        self.assertEqual(receipts.cashed(first, latest, GAMES, log, datetime(2026, 9, 28, 6, 0, tzinfo=timezone.utc)), [], '2 AM: the receipt carries it')
        self.assertEqual(receipts.cashed(first, latest, GAMES, log, self.SUNDAY_EVENING + timedelta(hours=4)), [], 'three hours on, it is old news')
        for entry in log['posts']:
            entry.pop('tweetId')
        self.assertEqual(receipts.cashed(first, latest, GAMES, log, self.SUNDAY_EVENING), [], 'never went out, nothing to quote')

    def test_fresh_morning_win_queues_after_quiet_hours_before_it_expires(self):
        first, latest, log = self.world()
        now = datetime(2026, 9, 28, 10, 45, tzinfo=timezone.utc)
        latest['NFL-2026-W4-a']['settledAt'] = '2026-09-28T10:45:00Z'
        [post] = receipts.cashed(first, latest, GAMES, log, now)
        self.assertEqual(post['due'].astimezone(gates.EASTERN).strftime('%H:%M'), '09:05')
        self.assertLess(post['due'], post['stale'])
        plans = [p for p in buffer_post.plan(first, latest, GAMES, now, log) if p[1] == 'cashed']
        self.assertEqual([p[0] for p in plans], [post['key']])
        self.assertGreaterEqual(plans[0][3], post['due'])
        self.assertLess(plans[0][3], post['stale'])
        log['posts'].append({'id': post['key'], 'kind': 'buffer:cashed'})
        self.assertFalse([p for p in buffer_post.plan(first, latest, GAMES, now, log) if p[1] == 'cashed'])
        latest['NFL-2026-W4-a']['settledAt'] = '2026-09-28T04:30:00Z'
        self.assertEqual(receipts.cashed(first, latest, GAMES, log, now), [], 'expired overnight win stays in the receipt')

    def test_the_planner_sends_it_once_right_away(self):
        first, latest, log = self.world()
        plans = [p for p in buffer_post.plan(first, latest, GAMES, self.SUNDAY_EVENING, log) if p[1] == 'cashed']
        self.assertEqual([(p[0], p[4]) for p in plans],
                         [('burnt:NFL-2026-W4-b', 'burnt-NFL-2026-W4-b'),
                          ('cashed:NFL-2026-W4-a', 'cooked-NFL-2026-W4-a'),
                          ('cashed:NFL-2026-W4-c', None)])
        self.assertLessEqual(plans[0][3] - self.SUNDAY_EVENING, timedelta(minutes=6), 'as it settles, plus bounded jitter')
        log['posts'].append({'id': 'cashed:NFL-2026-W4-a', 'kind': 'buffer:cashed'})
        again = [p[0] for p in buffer_post.plan(first, latest, GAMES, self.SUNDAY_EVENING, log) if p[1] == 'cashed']
        self.assertEqual(again, ['burnt:NFL-2026-W4-b', 'cashed:NFL-2026-W4-c'])

    def test_near_miss_is_narrow_and_old_results_do_not_gain_new_art(self):
        self.assertTrue(receipts.near_miss({'result': 'loss', 'market': 'recYds', 'actualValue': 47, 'line': 49.5}))
        self.assertFalse(receipts.near_miss({'result': 'loss', 'market': 'recYds', 'actualValue': 40, 'line': 49.5}))
        self.assertTrue(receipts.near_miss({'result': 'loss', 'market': 'car', 'actualValue': 16, 'line': 14.5}),
                        'one whole carry beyond an under threshold is a near miss')
        first, latest, log = self.world()
        cards = receipts.result_cards(first, latest, GAMES, self.SUNDAY_EVENING, log)
        self.assertEqual({row['card'] for row in cards},
                         {'cooked-NFL-2026-W4-a', 'burnt-NFL-2026-W4-b'})
        later = self.SUNDAY_EVENING + timedelta(hours=4)
        self.assertEqual(receipts.result_cards(first, latest, GAMES, later, {'posts': []}), [],
                         'a rebuild cannot create historical result art')
        self.assertEqual(receipts.result_cards(first, latest, GAMES, later,
                                               {'posts': [{'id': 'cashed:NFL-2026-W4-a'}]}), [],
                         'an old text-only result reaction cannot acquire newly rendered art')
        kept = receipts.result_cards(first, latest, GAMES, later,
                                     {'posts': [{'id': 'cashed:NFL-2026-W4-a',
                                                 'card': 'cooked-NFL-2026-W4-a'}]})
        self.assertEqual([row['card'] for row in kept], ['cooked-NFL-2026-W4-a'])


class LadderReceiptTests(unittest.TestCase):
    RUNG = dict(title='Ladder step 2: 2 legs at FanDuel', parlayType='ladder', riskUnits=0.25, odds=95, book='FanDuel',
                legs=[{'title': 'A 40+ receiving yards'}, {'title': 'B 50+ rushing yards'}],
                ladder={'run': 1, 'step': 2, 'stake': 75, 'payout': 146, 'banked': 19, 'bankThisWin': 29,
                        'bankedAfter': 48, 'nextStake': 117, 'totalAfter': 165, 'bankPercent': 20,
                        'ridePercent': 80, 'start': 50, 'goal': 1000})

    def test_complete_recap_reserves_age_notice_space_and_preserves_losses(self):
        from social_copy import x_ticket_copy
        rows = [pick(str(i), 'sun', title=('Long verified player name over 14.5 points'),
                     result='win' if i < 5 else 'loss') for i in range(7)]
        text = receipts.fit_result_rows(rows, 'Sunday recap: 4-2 on straights',
                                       'Parlays 0-1 · Net +2.01u', final_caption=True)
        self.assertLessEqual(receipts.x_post.tweet_length(x_ticket_copy(text, 'receipt')), 280)
        self.assertEqual(text.count('❌'), 2)
        self.assertIn('Net +2.01u', text)

    def test_morning_recap_shows_climb_outcome_without_exposing_its_units(self):
        day = datetime(2026, 11, 22).date()
        rung = pick('ladder', 'sun', **self.RUNG, result='loss', units=-3,
                    actual='legs: win, loss', publishedAt='2026-11-22T15:00:00Z')
        straight = pick('straight', 'sun', result='win', odds=100, riskUnits=1)
        first = {row['id']: row for row in (rung, straight)}
        games = {'sun': dict(GAMES['sun'], kickoff='2026-11-22T18:00:00Z')}
        receipt = receipts.day_receipt(day, first, {}, games, set(first))
        self.assertIn('Climb 0-1', receipt['text'])
        self.assertIn('Straights 1-0 (+1.00u)', receipt['text'])
        self.assertNotIn('-3.00u', receipt['text'])
        self.assertEqual(receipt['pickIds'], [straight['id'], rung['id']])
        self.assertEqual(rung['units'], -3)
        svg = ticket_card.daily_result_svg(receipt['dailyRows'], day.isoformat())
        self.assertIn('STRAIGHTS + PARLAYS NET +1.00u', svg)
        self.assertNotIn('-3.00u', svg)
        self.assertNotIn('CLIMB -', svg)
        caption = ' '.join(receipts.x_post.ladder_text(rung))
        self.assertIn('Step 2', caption)
        self.assertNotIn('$', caption)
        self.assertIn('Climb amounts are private', receipts.x_post.guard(caption + ' · 3u', rung))
        from check_svg import text_nodes
        priced = dict(rung, legs=[dict(leg, odds=-110) for leg in rung['legs']])
        art = '\n'.join(text_nodes(ticket_card.climb_svg(priced, games, art=[None, None])))
        self.assertIn('STEP 2', art)
        self.assertNotIn('$75', art)
        self.assertNotIn('3u', art)

    def test_current_climb_does_not_block_full_slate_with_private_dollars(self):
        rung = pick('l', 'sun', **self.RUNG, result='win', publishedAt='2026-11-08T15:17:05Z')
        self.assertEqual(receipts.label(rung), '80/20 Climb step 2')
        text = receipts.fit_result_rows([rung], 'Sunday: 1-0.', '#NFL')
        import social_style
        self.assertEqual(social_style.privacy_issues(text), [])

    def test_a_rung_is_named_by_its_step_and_money_and_kept_off_the_straight_record(self):
        rung = pick('l', 'sun', **self.RUNG, result='win')
        self.assertEqual(receipts.label(rung), '80/20 Climb step 2 ($75 → $146)')
        straight = pick('s', 'sun', result='loss')
        self.assertEqual(receipts.headline([rung, straight]), '0-1', 'the ladder is not a straight play')
        self.assertEqual(receipts.headline([rung]), '80/20 Climb 1-0')
        self.assertIn(('80/20 Climb', '1-0'), receipts.by_kind([rung, straight]))

    def test_a_cashed_rung_names_the_next_step_and_the_top_of_the_ladder_says_so(self):
        head, body = receipts.ladder_cashed(pick('l', 'sun', **self.RUNG))
        self.assertEqual((head, body), ('Step 2 cashed ✅ $146 back.', '$29 to the bank, $117 rides on step 3.'))
        top = dict(self.RUNG, ladder=dict(self.RUNG['ladder'], step=5, stake=675, payout=850, banked=150,
                                          bankThisWin=170, bankedAfter=320, nextStake=680, totalAfter=1000))
        head, body = receipts.ladder_cashed(pick('l', 'sun', **top))
        self.assertEqual((head, body), ('🪜 80/20 Climb complete: $50 → $1,000 in 5 steps', '$320 banked along the way.'))

    def test_an_overnight_ladder_win_queues_a_morning_result_card_instead_of_expiring(self):
        rung = pick('ladder', 'sun', **self.RUNG)
        rung['id'] = 'NFL-2026-W4-ladder'
        first = {rung['id']: rung}
        latest = {rung['id']: {'result': 'win', 'settledAt': '2026-09-28T04:00:00Z'}}
        log = {'posts': [{'id': rung['id'], 'kind': 'buffer:play', 'tweetId': '123'}]}
        morning_run = datetime(2026, 9, 28, 10, 45, tzinfo=timezone.utc)  # 6:45 AM ET
        [post] = receipts.cashed(first, latest, GAMES, log, morning_run)
        self.assertEqual(post['card'], 'ladder-result-NFL-2026-W4-ladder')
        self.assertEqual(post['due'].astimezone(gates.EASTERN).strftime('%H:%M'), '09:05')
        self.assertGreater(post['stale'], post['due'])
        self.assertIn('$117 rides on step 3', post['text'])
        [card] = receipts.ladder_result_cards(first, latest, morning_run)
        self.assertEqual(card['card'], post['card'])
        self.assertEqual(card['pick']['result'], 'win')

    def test_a_late_climb_win_verified_before_the_cutoff_posts_now(self):
        rung = pick('ladder', 'sun', **self.RUNG)
        rung['id'] = 'NFL-2026-W5-ladder-late'
        first = {rung['id']: rung}
        latest = {rung['id']: {'result': 'win', 'settledAt': '2026-10-12T03:50:00Z'}}  # 11:50 PM ET
        log = {'posts': [{'id': rung['id'], 'kind': 'buffer:play', 'tweetId': '123'}]}
        verified = datetime(2026, 10, 12, 4, 18, tzinfo=timezone.utc)  # 12:18 AM ET
        [post] = receipts.cashed(first, latest, GAMES, log, verified)
        self.assertEqual(post['due'], verified)
        self.assertEqual(post['card'], 'ladder-result-NFL-2026-W5-ladder-late')

    def test_a_primetime_win_verified_before_one_am_posts_now(self):
        rung = pick('ladder', 'sun', **self.RUNG)
        rung['id'] = 'NFL-2026-W5-ladder-midnight'
        first = {rung['id']: rung}
        latest = {rung['id']: {'result': 'win', 'settledAt': '2026-10-12T04:40:00Z'}}
        log = {'posts': [{'id': rung['id'], 'kind': 'buffer:play', 'tweetId': '123'}]}
        verified = datetime(2026, 10, 12, 4, 48, tzinfo=timezone.utc)  # 12:48 AM ET
        [post] = receipts.cashed(first, latest, GAMES, log, verified)
        self.assertEqual(post['due'], verified)

        held = datetime(2026, 10, 12, 5, 5, tzinfo=timezone.utc)  # 1:05 AM ET
        latest[rung['id']]['settledAt'] = '2026-10-12T05:02:00Z'
        [post] = receipts.cashed(first, latest, GAMES, log, held)
        self.assertEqual(post['due'].astimezone(gates.EASTERN).strftime('%H:%M'), '09:05')

    def test_a_ladder_loss_posts_the_restart_and_protected_bank(self):
        rung = pick('ladder', 'sun', **self.RUNG)
        rung['id'] = 'NFL-2026-W4-ladder-loss'
        first = {rung['id']: rung}
        latest = {rung['id']: {'result': 'loss', 'actual': 'legs: win, loss',
                               'settledAt': '2026-09-28T01:00:00Z'}}
        log = {'posts': [{'id': rung['id'], 'kind': 'buffer:play', 'tweetId': '123'}]}
        now = datetime(2026, 9, 28, 1, 15, tzinfo=timezone.utc)
        [post] = receipts.cashed(first, latest, GAMES, log, now)
        self.assertEqual(post['key'], 'ladder-loss:NFL-2026-W4-ladder-loss')
        self.assertIn('Back to $50', post['text'])
        self.assertIn('$19 stays in the bank', post['text'])


class DailyTests(unittest.TestCase):
    def test_house_posts_omit_automatic_touchdown_lean_followups(self):
        now = datetime(2026, 11, 17, 5, 0, tzinfo=timezone.utc)
        history = {'posts': [{'id': 'research:end-zone:2026-11-16', 'kind': 'buffer:research',
                             'sentAt': '2026-11-16T15:30:00Z',
                             'research': {'type': 'td-lean', 'player': 'Runner', 'athleteId': '12',
                                          'gameId': 'NFL-456', 'league': 'NFL',
                                          'kickoff': '2026-11-17T01:15:00Z'}}]}
        final = {'456': {'players': [{'id': '12', 'rushTD': 1}]}}
        with patch('boxscores.stored', return_value=final), \
                patch('research_posts.post', return_value=None):
            queued = receipts.house_posts({}, {}, {}, history, now, log=lambda *_: None)
        self.assertFalse(any(row['key'].startswith('research:td-hit:') for row in queued))

    def test_weekly_projection_sheet_returns_to_the_house_queue_once(self):
        now = datetime(2026, 10, 17, 14, 30, tzinfo=timezone.utc)
        projection = {'key': 'sheet:CFB:2026-10-17', 'kind': 'sheet', 'card': 'sheet-cfb-2026-10-17',
                      'text': 'Full college projections', 'due': now, 'stale': now + timedelta(hours=1)}
        with patch('sheet.post', return_value=projection), \
                patch('research_posts.post', return_value=None), \
                patch('sports_posts.post', return_value=None), \
                patch.object(receipts, 'ready', return_value=[]), \
                patch.object(receipts, 'book', return_value=None), \
                patch.object(receipts, 'cashed', return_value=[]):
            queued = receipts.house_posts({}, {}, {}, {'posts': []}, now)
            self.assertEqual([row['key'] for row in queued], ['sheet:CFB:2026-10-17'])
            served = {'posts': [{'id': projection['key'], 'sentAt': '2026-10-17T14:31:00Z'}]}
            self.assertEqual(receipts.house_posts({}, {}, {}, served, now), [])

    def test_the_book_fills_an_empty_evening_and_only_then(self):
        first, latest, log = world()
        tuesday_evening = datetime(2026, 9, 29, 21, 30, tzinfo=timezone.utc)      # Tue 5:30 PM ET
        post = receipts.book(first, latest, GAMES, log, tuesday_evening)
        self.assertEqual(post['text'].split('\n')[:2], ['Season through Sep 28: 3-1', 'Player props 1-0'])
        wednesday = receipts.book(first, latest, GAMES, log, tuesday_evening + timedelta(days=1))
        self.assertNotEqual(wednesday['text'], post['text'], 'a quiet day after a quiet day never repeats the same post')
        self.assertIn('Player props 1-0\nGame lines 2-1\nFun parlays 0-1 · 0.25u', post['text'])
        self.assertEqual(post['text'].count('0.25u'), 1, 'only the fun ticket names its smaller stake')
        self.assertEqual(post['due'].astimezone(gates.EASTERN).strftime('%a %H:%M'), 'Tue 18:00')
        self.assertIsNone(receipts.book(first, latest, GAMES, log, datetime(2026, 9, 29, 14, 0, tzinfo=timezone.utc)), 'not before 5 PM')
        busy = dict(log, posts=log['posts'] + [{'id': 'r', 'kind': 'buffer:receipt', 'dueAt': '2026-09-29T13:00:00Z'}])
        self.assertIsNone(receipts.book(first, latest, GAMES, busy, tuesday_evening), 'the day already had a post')
        self.assertIsNone(receipts.book(first, {}, GAMES, {'posts': []}, tuesday_evening), 'nothing settled, nothing to show')
        only = {k: v for k, v in first.items() if k == 'NFL-2026-W4-a'}
        lone = receipts.book(only, latest, GAMES, {'posts': []}, tuesday_evening)['text']
        self.assertEqual(lone.count('1-0'), 1, 'one kind of play: no line repeating the season')


if __name__ == '__main__':
    unittest.main()

class CrossSportDailyTest(unittest.TestCase):
    def test_published_nba_grade_is_required_and_loss_is_rendered(self):
        import ticket_card
        from datetime import date
        now = datetime(2026, 11, 11, 12, 40, tzinfo=timezone.utc)
        day = date(2026, 11, 10)
        basketball = dict(id='NBA-reviewed-prop', marketType='player', league='NBA',
                          player='Example Player', athleteId='123', stat='pts', odds=-110,
                          riskUnits=1, direction='over', line=7.5, kickoff='2026-11-11T04:00Z',
                          publishedAt='2026-11-10T20:00Z')
        games = {'game': dict(GAMES['sun'], kickoff='2026-11-10T22:00Z')}
        football = pick('game', 'game', posted=True, result='win', odds=100)
        first = {football['id']: football}
        nba_receipt = {'id': basketball['id'], 'kind': 'buffer:nba-trial', 'nbaPick': True,
                       'discord': {'state': 'sent', 'sentAt': '2026-11-10T20:01Z'}}
        log = {'posts': [nba_receipt]}
        undelivered = dict(basketball, id='undelivered', player='Private NBA admission',
                           result='win', actual=9, settledAt='2026-11-11T06:30Z')
        log['posts'].append(dict(nba_receipt, id=undelivered['id'],
                                 discord={'state': 'pending', 'sentAt': '2026-11-10T20:01Z'},
                                 sentAt='2026-11-11T13:00Z'))
        with patch('nba_trial_runtime.public_rows', return_value=[basketball, undelivered]):
            self.assertIsNone(receipts.day_receipt(day, first, {}, games, set(first), now, log))
            basketball.update(result='loss', actual=5, settledAt='2026-11-11T06:30Z')
            recap = receipts.day_receipt(day, first, {}, games, set(first), now, log)
        self.assertEqual(recap['key'], 'receipt:day:2026-11-10')
        self.assertEqual(recap['due'].hour, 13)
        self.assertEqual(recap['title'], '1-1')
        self.assertIn('Example Player', recap['text'])
        self.assertNotIn('Private NBA admission', recap['text'])
        self.assertEqual(recap['pickIds'], [football['id'], basketball['id']])
        data = ticket_card.final_data(recap['dailyRows'], str(day))
        self.assertEqual(data['net_units'], 0)
        self.assertEqual([r['result'] for r in data['rows']], ['hit', 'miss'])

    def test_cbb_only_day_requires_a_complete_graded_daily_recap(self):
        import cbb_picks
        import ticket_card
        day = datetime(2026, 11, 17, tzinfo=timezone.utc).date()
        now = datetime(2026, 11, 18, 13, 20, tzinfo=timezone.utc)
        kickoff = '2026-11-18T01:00Z'
        play = dict(id='CBB-total', league='CBB', marketType='total', direction='under',
                    line=150.5, book='DraftKings', odds=-110, riskUnits=1,
                    kickoff=kickoff, publishedAt='2026-11-17T22:00Z',
                    game={'teams': {'away': {'abbreviation': 'AWAY'}, 'home': {'abbreviation': 'HOME'}}})
        private = dict(play, id='CBB-private')
        posts = [
            {'id': play['id'], 'kind': 'buffer:cbb-pick', 'cbbPick': True,
             'discord': {'state': 'sent', 'sentAt': '2026-11-17T22:01Z',
                         'messageId': '1571763542208675944'}},
            {'id': private['id'], 'kind': 'buffer:cbb-pick', 'cbbPick': True,
             'bufferPostId': 'queued-but-not-sent', 'dueAt': '2026-11-17T22:30Z'},
        ]
        log = {'posts': posts}
        with patch.object(cbb_picks, 'public_rows', return_value=[play, private]):
            self.assertIsNone(receipts.day_receipt(day, {}, {}, {}, set(), now, log))
            play.update(result='loss', actual=153, settledAt='2026-11-18T03:05Z')
            before_final = datetime(2026, 11, 18, 3, tzinfo=timezone.utc)
            self.assertIsNone(receipts.day_receipt(day, {}, {}, {}, set(), before_final, log))
            recap = receipts.day_receipt(day, {}, {}, {}, set(), now, log)
            self.assertEqual(recap['pickIds'], [play['id']])
            self.assertEqual(recap['card'], 'receipt-day-2026-11-17-all-sports')
            self.assertEqual(recap['due'].hour, 13)
            self.assertIn('AWAY/HOME UNDER 150.5', recap['text'])
            self.assertIn('Game total: 153', ticket_card.daily_result_svg(recap['dailyRows'], str(day)))
            self.assertIn('individual Final', receipts.prior_day_results_hold({}, {}, {}, log, now))
            posts[0]['discord']['result'] = {
                'state': 'sent', 'sentAt': '2026-11-18T03:07Z', 'messageId': '1571763542208675945'}
            self.assertIn('ready but not delivered', receipts.prior_day_results_hold({}, {}, {}, log, now))
            posts.append({'id': recap['key'], 'resultPickIds': [private['id']],
                          'sentAt': '2026-11-18T13:00Z', 'tweetId': '2123456789012345678',
                          'link': 'https://x.com/keenkooks/status/2123456789012345678',
                          'discord': {'state': 'sent', 'sentAt': '2026-11-18T13:01Z',
                                      'messageId': '1571763542208675946'}})
            self.assertIn('ready but not delivered', receipts.prior_day_results_hold({}, {}, {}, log, now))
            posts[-1]['resultPickIds'] = recap['pickIds']
            self.assertIsNone(receipts.prior_day_results_hold({}, {}, {}, log, now))


    def test_early_daily_receipt_reserves_eight_before_late_individual_or_research(self):
        now = datetime(2026, 11, 11, 12, 50, tzinfo=timezone.utc)
        deadline = now + timedelta(hours=4)
        house = [
            dict(key='cashed:prior', kind='cashed', text='Win', due=now, stale=deadline, card='win'),
            dict(key='receipt:day:2026-11-10', kind='receipt', text='Tuesday: 5-0.',
                 due=now + timedelta(minutes=10), stale=deadline, card='recap'),
        ]
        with patch.object(receipts, 'house_posts', return_value=house):
            planned = buffer_post.plan({}, {}, {}, now, {'posts': []})
        self.assertEqual(planned[0][:2], ('receipt:day:2026-11-10', 'receipt'))
        self.assertEqual(planned[0][3], now + timedelta(minutes=10))
        self.assertGreater(planned[1][3], planned[0][3])
