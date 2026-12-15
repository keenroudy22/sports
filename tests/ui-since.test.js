'use strict';
/* Results (owner, Dec 4: "the main page should just be straights. This way we can learn and track it better"): every tab
   opens with since Nov 29 beside the whole season, then shows which bets make money. Same ledgers and unit math as the
   calendar, so nothing here recounts the record. */
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const C = require('../site/core.js'), L = require('../site/live.js'), P = require('../site/personal.js');

const NOW = Date.parse('2026-12-01T18:00:00Z');
class FixedDate extends Date { constructor(...a) { super(...(a.length ? a : [NOW])); } static now() { return NOW; } }
const load = () => {
  const s = { module: { exports: {} }, exports: {}, KRCore: C, KRLive: L, KRPersonal: P, document: { querySelector: () => null },
    localStorage: { getItem: () => null, setItem: () => {} }, console, URL, URLSearchParams, Intl, Date: FixedDate, Math, Map, Set, Promise,
    AbortController, TextEncoder, TextDecoder, setTimeout, clearTimeout, setInterval, clearInterval };
  s.globalThis = s; s.self = s; s.window = s;
  vm.runInNewContext(fs.readFileSync('site/app.js', 'utf8'), s);
  vm.runInNewContext(fs.readFileSync('site/app-more.js', 'utf8'), s);
  return s.KRMore(s.module.exports.moreContext({ get: async () => ({}), maybe: async () => null }));
};
const play = (id, kickoff, result, odds = -110, extra = {}) => ({ id, league: 'NBA', kind: 'props', odds, result, kickoff, posted: true,
  delivery: { xAt: kickoff }, title: id, displayTitle: id, book: 'DraftKings', ...extra });

const picks = [
  play('before', '2026-11-28T23:00:00Z', 'loss'),
  play('late-28th', '2026-11-29T03:30:00Z', 'loss'),            // 10:30 PM Eastern on Nov 28: before the change
  play('w1', '2026-11-29T18:00:00Z', 'win', 100, { market: 'reb', direction: 'under', dailyChefDay: '2026-11-29' }),
  play('w2', '2026-11-30T00:00:00Z', 'win', -200, { market: 'reb', direction: 'over' }),
  play('l1', '2026-11-30T18:00:00Z', 'loss', -110, { league: 'NFL', kind: 'gamePicks', marketType: 'moneyline' }),
  play('open', '2026-12-02T00:00:00Z', null),
  play('unposted', '2026-11-30T18:00:00Z', 'win', -110, { posted: false, delivery: {} }),
  play('full', '2026-11-30T18:00:00Z', 'win', 100, { lane: 'gut_call', riskUnits: 0.5 }),
  { id: 'ticket', league: 'NBA', kind: 'parlays', parlayType: 'longshot', odds: 400, riskUnits: 0.25, result: 'loss', posted: true,
    kickoff: '2026-11-30T01:00:00Z', legs: ['a', 'b'], title: 'Fun ticket', displayTitle: 'Fun ticket' },
  { id: 'double', league: 'NBA', kind: 'parlays', parlayType: 'longshot', parlayStyle: 'daily-double', odds: 100, riskUnits: 0.25, result: 'win',
    posted: true, kickoff: '2026-11-30T01:00:00Z', legs: ['a', 'b'], title: 'Daily Double', displayTitle: 'Daily Double' }];
const tiles = (html) => [...html.matchAll(/<small>([^<]+)<\/small><b class="num">([^<]+)<\/b><span class="(\w*)">([^<]+)<\/span><span>([^<]+)<\/span>/g)].map(m => m.slice(1));

test('the top card counts only plays from Nov 29 Eastern on beside the season, for the tab it is on', () => {
  const V = load(), top = ledger => tiles(V.resultTiles(picks, picks, ledger, 'This season'));
  assert.deepEqual(top('best'), [['Since Nov 29', '2–1', 'green', '+0.50u', '3 graded'], ['This season', '2–3', 'red', '−1.50u', '5 graded'],
    ['Nov 30', '0–1', 'red', '−1.00u', '1 graded']], 'the unposted play, the Full Send and the tickets never enter the straights');
  assert.deepEqual(top('chef').map(t => t[1]), ['1–0', '1–0', '1–0']);
  assert.deepEqual(top('double').map(t => [t[1], t[3]]), [['1–0', '+0.25u'], ['1–0', '+0.25u'], ['1–0', '+0.25u']]);
  assert.deepEqual(top('fun').map(t => [t[1], t[3]]), [['0–1', '−0.25u'], ['0–1', '−0.25u'], ['0–1', '−0.25u']], 'a Daily Double is never also a parlay');
  assert.deepEqual(top('all')[1].slice(1, 4), ['4–4', 'red', '−1.00u'], 'All holds every posted play once, except the Climb');
  assert.match(V.resultTiles(picks, picks, 'best', 'This season'), /Every play before that still counts in the season/);
});

test("What's working ranks the same straights by sport, bet and side, and pools the small samples", () => {
  const V = load(), rows = (html, name) => html.split(`data-split="${name}"`)[1].split('class="ww-block"')[0].split('<div class="ww-row">').slice(1).map(r => [
    r.match(/<b>([^<]+)<\/b>/)[1], (r.match(/class="ww-now">([^<]+)</) || [0, '–'])[1], r.match(/class="ww-wl">([^<]+)</)[1],
    (r.match(/class="ww-u num ?(\w*)">/) || [0, ''])[1], r.match(/class="ww-u[^"]*">([^<]+)</)[1]]);
  const straights = picks.filter(p => ['before', 'late-28th', 'w1', 'w2', 'l1', 'open'].includes(p.id)), html = V.working(straights, 'best');
  assert.deepEqual(rows(html, 'Sport'), [['NBA', '2–0', '2–2', 'red', '−0.50u'], ['NFL', '0–1', '0–1', 'red', '−1.00u']]);
  assert.deepEqual(rows(html, 'Bet'), [['Everything else', '2–1', '2–3', 'red', '−1.50u']], 'under five graded plays a kind of bet has no row of its own');
  assert.deepEqual(rows(html, 'Side').map(r => r[0]), ['Unders', 'Overs', 'Teams']);
  const five = V.working([1, 2, 3, 4, 5].map(i => play(`r${i}`, '2026-11-30T18:00:00Z', 'win', 100, { market: 'reb', direction: 'over' })), 'best');
  assert.deepEqual(rows(five, 'Bet'), [['NBA rebounds', '5–0', '5–0', 'green', '+5.00u']]);
  assert.deepEqual(rows(V.working(picks.filter(p => p.id === 'ticket'), 'fun'), 'Legs').map(r => r[0]), ['2 legs']);
  assert.deepEqual(rows(V.working(picks.filter(p => p.posted), 'all'), 'Kind').map(r => r[0]), ['Full Sends', 'Daily Doubles', 'Parlays', 'Straights']);
  assert.equal(V.working([], 'best'), '');
  assert.match(five, /class="ww-card up"><small>Best spot<\/small><b>NBA<\/b>/, 'the best spot needs five graded plays');
  assert.match(five, /role="img" aria-label="Last 5: W W W W W"/, 'each row shows its last results in words for screen readers');
  assert.deepEqual(rows(five, 'Price').map(r => r[0]), ['Plus money']);
  assert.doesNotMatch(html, /ww-card/, 'no highlight card from fewer than five plays');
});
