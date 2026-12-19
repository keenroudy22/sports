import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import football_reviewed_props as f
import gates

NOW = datetime(2026, 11, 29, 19, 30, tzinfo=timezone.utc)


def stamp(value):
    return value.strftime('%Y-%m-%dT%H:%M:%SZ')


class ReviewedFootballProps(unittest.TestCase):
    def setUp(self):
        self.game = {'id': 'NFL-1', 'league': 'NFL', 'state': 'pre', 'kickoff': stamp(NOW + timedelta(hours=2))}
        self.ctx = SimpleNamespace(now=NOW, games={'NFL-1': self.game})
        review = {'method': f.METHOD, 'reviewer': 'kookn-desk', 'reviewedAt': stamp(NOW - timedelta(minutes=10)),
                  'why': 'Five targets in each of his last four games gives him a path to four catches.',
                  'risk': 'Pressure on his quarterback could cut the short passing game.',
                  'role': 'Listed starting tight end for this game with a full snap share.',
                  'sources': [{'kind': 'role', 'url': 'https://www.example-team.com/news/depth-chart',
                               'fact': 'Team depth chart lists him as the starting tight end.',
                               'checkedAt': stamp(NOW - timedelta(minutes=30))}]}
        self.pick = {'selectionMethod': f.METHOD, 'athleteId': '7', 'market': 'rec', 'line': 3.5,
                     'direction': 'over', 'book': 'FanDuel', 'odds': 124, 'gameIds': ['NFL-1'],
                     'sourceReview': review, 'why': review['why'], 'risk': review['risk']}

    def test_clear_review_passes(self):
        self.assertIsNone(f.refusal(self.pick, self.ctx))

    def test_kind_and_rules_drop_model_value_and_teammate_news(self):
        self.assertEqual(gates.kind_of(self.pick), 'sourcedProp')
        rules = gates.RULES['sourcedProp']
        for kept in (gates.prop_injury_clear, gates.card_cap, gates.player_overlap, gates.fresh_quote,
                     gates.two_sided_straight, gates.not_started, gates.reviewed_football_prop):
            self.assertIn(kept, rules)
        for dropped in (gates.lean_nothing_against, gates.qb_available, gates.prop_market_not_trailing,
                        gates.player_projection_sanity, gates.qb_change_recent, gates.best_quote_by_ev):
            self.assertNotIn(dropped, rules)

    def test_ordinary_props_keep_their_existing_kind(self):
        ordinary = dict(self.pick, modelLean=True)
        ordinary.pop('selectionMethod')
        self.assertEqual(gates.kind_of(ordinary), 'propLean')

    def test_missing_or_stale_review_holds(self):
        stale = dict(self.pick, sourceReview=dict(self.pick['sourceReview'],
                                                  reviewedAt=stamp(NOW - timedelta(hours=3))))
        self.assertIn('older than two hours', f.refusal(stale, self.ctx))
        self.assertIn('explicit desk review', f.refusal(dict(self.pick, sourceReview=None), self.ctx))

    def test_delayed_send_keeps_the_original_review(self):
        source = dict(self.pick['sourceReview']['sources'][0], checkedAt=stamp(NOW - timedelta(hours=4)))
        stale = dict(self.pick, publishedAt=stamp(NOW - timedelta(minutes=5)),
                     sourceReview=dict(self.pick['sourceReview'], reviewedAt=stamp(NOW - timedelta(hours=3)),
                                       sources=[source]))
        self.assertIsNone(f.refusal(stale, self.ctx, send_recheck=True))

    def test_a_play_already_on_discord_still_reaches_x_after_its_review_turns_two_hours_old(self):
        # Dec 19: Bishop and Brown went out on Discord at 9:02, the site took 18 minutes, and X gave up on both.
        from unittest import mock
        import run
        source = dict(self.pick['sourceReview']['sources'][0], checkedAt=stamp(NOW - timedelta(minutes=140)))
        pick = dict(self.pick, quotedAt=stamp(NOW - timedelta(minutes=130)), expiresAt=stamp(NOW - timedelta(minutes=10)),
                    sourceReview=dict(self.pick['sourceReview'], reviewedAt=stamp(NOW - timedelta(minutes=130)),
                                      sources=[source]))
        sent = {'league': 'NFL', 'pick': pick, 'discordSentAt': stamp(NOW - timedelta(minutes=20))}
        clear = SimpleNamespace(ok=True, reason='')
        with mock.patch.object(gates, 'prop_injury_clear', return_value=clear), \
                mock.patch.object(gates, 'totals_policy', return_value=clear), \
                mock.patch.object(gates, 'fresh_quote', return_value=clear), \
                mock.patch.object(gates, 'exact_price_pairs', return_value=[{'book': 'FanDuel', 'side': 126}]) as pairs:
            held = run.private_release_refusal(sent, self.ctx, NOW)
            self.assertNotIn('two hours', held or '')
            self.assertNotIn('expired', held or '')
            pairs.return_value = [{'book': 'FanDuel', 'side': 110}]      # the price got worse: X stays quiet
            self.assertIn('no longer pays', run.private_release_refusal(sent, self.ctx, NOW))
            private = {key: value for key, value in sent.items() if key != 'discordSentAt'}
            with mock.patch('passed_today.refusal', return_value=None):
                self.assertIn('older than two hours', run.private_release_refusal(private, self.ctx, NOW))

    def test_review_needs_specific_words_and_sources(self):
        thin = dict(self.pick['sourceReview'], risk='short')
        self.assertIn('countercase', f.refusal(dict(self.pick, sourceReview=thin, risk='short'), self.ctx))
        plain = dict(self.pick['sourceReview'], sources=[dict(self.pick['sourceReview']['sources'][0],
                                                             url='http://example.com/x')])
        self.assertIn('HTTPS', f.refusal(dict(self.pick, sourceReview=plain), self.ctx))

    def test_public_words_must_match_the_review(self):
        self.assertIn('reviewed words', f.refusal(dict(self.pick, why='Something else entirely, rewritten later.'),
                                                  self.ctx))

    def test_release_window_and_game_day(self):
        self.game['kickoff'] = stamp(NOW + timedelta(minutes=10))
        self.assertIn('release window', f.refusal(self.pick, self.ctx))
        self.game['kickoff'] = stamp(NOW + timedelta(days=1))
        self.assertIn('game day', f.refusal(self.pick, self.ctx))

    def test_scope_is_football_straight_props_at_two_books(self):
        self.assertIn('DraftKings or FanDuel', f.refusal(dict(self.pick, book='BetMGM'), self.ctx))
        self.assertIn('straights only', f.refusal(dict(self.pick, legs=[{}]), self.ctx))
        self.assertIn('receptions', f.refusal(dict(self.pick, market='pts'), self.ctx))
        self.game['league'] = 'NBA'
        self.assertIn('NFL or CFB', f.refusal(self.pick, self.ctx))

    def test_backstop_review_must_be_marked_automated(self):
        review = dict(self.pick['sourceReview'], reviewer='kookn-backstop')
        self.assertIn('automated', f.refusal(dict(self.pick, sourceReview=review), self.ctx))
        self.assertIsNone(f.refusal(dict(self.pick, sourceReview=dict(review, automated=True)), self.ctx))
        self.assertIn('explicit desk review',
                      f.refusal(dict(self.pick, sourceReview=dict(review, reviewer='someone')), self.ctx))

    def test_not_effective_before_the_rulebook(self):
        ctx = SimpleNamespace(now=f.EFFECTIVE - timedelta(minutes=1), games=self.ctx.games)
        self.assertIn('not effective', f.refusal(self.pick, ctx))

    def test_reviewed_props_are_not_expired_by_the_next_desk_run(self):
        later = NOW + timedelta(hours=3)
        self.game['kickoff'] = stamp(later)
        ctx = SimpleNamespace(now=NOW, games={'NFL-1': self.game})
        pick = dict(self.pick, quotedAt=stamp(NOW), expiresAt=stamp(NOW + timedelta(hours=2)))
        self.assertTrue(gates.expiry_ok(pick, ctx).ok)
        self.assertFalse(gates.expiry_ok(dict(pick, expiresAt=stamp(NOW + timedelta(hours=2, minutes=50))), ctx).ok)
        # Owner, Dec 16: the capture lives six hours (it was two), kickoff 15 minutes still caps it.
        self.assertTrue(gates.expiry_ok(dict(pick, expiresAt=stamp(NOW + timedelta(hours=2, minutes=5))), ctx).ok)
        old = dict(pick, quotedAt=stamp(NOW - timedelta(hours=5)), expiresAt=stamp(NOW + timedelta(hours=1)))
        self.assertTrue(gates.expiry_ok(old, ctx).ok)
        self.assertFalse(gates.expiry_ok(dict(old, expiresAt=stamp(NOW + timedelta(hours=1, minutes=5))), ctx).ok)
        ordinary = dict(pick, selectionMethod=None)
        self.assertFalse(gates.expiry_ok(ordinary, ctx).ok)

    def test_football_reasons_show_their_numbers_from_december_3(self):
        now = datetime(2026, 12, 6, 15, 0, tzinfo=timezone.utc)
        self.game['kickoff'] = stamp(now + timedelta(hours=3))
        ctx = SimpleNamespace(now=now, games={'NFL-1': self.game})
        source = {'kind': 'stats', 'url': 'https://www.espn.com/nfl/player/gamelog/_/id/7', 'checkedAt': stamp(now - timedelta(minutes=30)),
                  'fact': 'Targets the last four: 5, 7, 5, 6. Catches: 4, 5, 4, 5. Tampa Bay allows 6.1 catches a game to tight ends.'}

        def held(**change):
            review = {**self.pick['sourceReview'], 'reviewedAt': stamp(now - timedelta(minutes=5)), 'sources': [source],
                      'case': ['He caught 4 or more in all four of them.', 'Tampa Bay allows 6.1 catches a game to tight ends.'], **change}
            return f.refusal(dict(self.pick, sourceReview=review, why=review['why']), ctx)

        self.assertIsNone(held())
        self.assertIn('"case"', held(case=None))
        self.assertIn('number besides the line', held(why='His steady usage in the short game has not been priced in yet.'))
        self.assertIn('The reason says under 3.5', held(why='Five targets a game and I still like him under 3.5 catches here.'))
        self.assertIsNone(held(case=None, why='He has 4 or more catches in 4 of the last 4 games, and FanDuel has the over at +124.',
                               reviewer='kookn-backstop', automated=True))

    def test_the_post_says_the_desks_own_reason_or_the_play_is_not_queued(self):
        """Dec 3: Kelce's reason was over the compact limit, so the post said he was not on the injury list instead."""
        import x_post
        why = ('The Rams keep losing tight ends: 5 of the last 6 lead tight ends caught at least 5 on them. '
               'Kelce has 7 targets in each of his last 2.')
        pick = dict(self.pick, id='NFL-kelce', title='Travis Kelce over 4.5 receptions', line=4.5, position='TE', lane='best_bet',
                    sourceReview={**self.pick['sourceReview'], 'why': why}, why=why,
                    dossier={'reasons': [{'text': 'Kelce is not on the Chiefs injury list.'}]})
        history = [{'kind': 'buffer:play', 'reasonKind': x_post.reason_kind(why), 'postedAt': stamp(NOW)}] * 2
        self.assertEqual(x_post._choose_reason(pick, why, history, stamp(NOW)[:10]), why)
        self.assertNotEqual(x_post._choose_reason(dict(pick, selectionMethod=None), why, [], ''), why)      # other routes as before

        with tempfile.TemporaryDirectory() as folder, \
                patch.object(x_post, 'do_draft', return_value=('Best Bet: Kelce over 4.5\n\nKelce is not on the injury list.', pick, None)), \
                patch.object(x_post, 'guard', return_value=[]):
            ctx = SimpleNamespace(games={'NFL-1': self.game}, first={}, latest={})
            queued, held = f.enqueue(pick, ctx, NOW, folder)
        self.assertIsNone(queued)
        self.assertIn('Shorten "why"', held)

    def test_caption_guard_does_not_require_a_model_chance_for_this_route(self):
        source = (Path(__file__).resolve().parents[1] / 'scripts' / 'x_post.py').read_text(encoding='utf-8')
        self.assertIn("reviewed_prop = pick.get('selectionMethod') == 'sourced-football-prop-v1'", source)
        self.assertIn("and not reviewed_prop:", source)

    def test_release_recheck_skips_only_the_model_tier_for_this_route(self):
        source = (Path(__file__).resolve().parents[1] / 'scripts' / 'run.py').read_text(encoding='utf-8')
        start = source.index('def private_release_refusal')
        body = source[start:source.index('\ndef ', start + 1)]
        self.assertIn("pick.get('selectionMethod') != 'sourced-football-prop-v1'", body)
        self.assertIn('football_reviewed_props.refusal(dict(pick, publishedAt=public_at) if public_at else pick, ctx, now,', body)
        self.assertIn('gates.prop_injury_clear(pick, ctx)', body)


if __name__ == '__main__':
    unittest.main()
