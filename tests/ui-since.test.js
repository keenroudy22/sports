'use strict';
/* Results › Since the new kitchen opened (owner, Dec 1: "add the since Nov 29 view"): the calendar's own ledgers and
   unit math from Nov 29 Eastern on, beside, never instead of, the season record. */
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

test('the since view counts only plays from Nov 29 Eastern on, with the calendar ledgers and posted prices', () => {
  const picks = [
    play('before', '2026-11-28T23:00:00Z', 'loss'),
    play('late-28th', '2026-11-29T03:30:00Z', 'loss'),            // 10:30 PM Eastern on Nov 28: before the new kitchen
    play('w1', '2026-11-29T18:00:00Z', 'win', 100),
    play('w2', '2026-11-30T00:00:00Z', 'win', -200),
    play('l1', '2026-11-30T18:00:00Z', 'loss'),
    play('open', '2026-12-02T00:00:00Z', null),
    play('unposted', '2026-11-30T18:00:00Z', 'win', -110, { posted: false, delivery: {} }),
    { id: 'ticket', league: 'NBA', kind: 'parlays', parlayType: 'longshot', odds: 400, riskUnits: 0.25, result: 'loss', posted: true,
      kickoff: '2026-11-30T01:00:00Z', legs: ['a', 'b'], title: 'Fun ticket', displayTitle: 'Fun ticket' }];
  const html = load().sinceRebuild(picks, 'ALL', '2026-12-01');
  assert.match(html, /Since the new kitchen opened · Nov 29/);
  assert.match(html, /<small>Best bets<\/small><b class="num">2–1<\/b><span class="green">\+0\.50u<\/span><span>3 graded<\/span>/,
    '+1.00 and +0.50 won, 1.00 lost; the unposted play and everything before Nov 29 Eastern stay out');
  assert.match(html, /<small>All plays<\/small><b class="num">2–2<\/b><span class="green">\+0\.25u<\/span><span>4 graded · 1 open<\/span>/);
  assert.match(html, /<small>Fun tickets<\/small><b class="num">0–1<\/b><span class="red">−0\.25u<\/span>/);
  assert.match(html, /3 days, 4 graded plays: an early sample, so the full season below is the real test\. Every play before Nov 29 still counts in the season record\./);
  assert.equal(load().sinceRebuild(picks.slice(0, 2), 'ALL', '2026-12-01'), '', 'nothing since Nov 29: no panel');
  assert.equal(load().sinceRebuild(picks, 'NFL', '2026-12-01'), '', 'the sport filter applies');
});

test('Results shows the since view above the calendar only on the default season view', () => {
  const src = fs.readFileSync('site/app-more.js', 'utf8');
  assert.match(src, /const since = state\.record\.season === 'current' && state\.record\.phase === 'current' \? sinceRebuild\(every\.filter\(inLeague\), state\.league\) : '';/);
  assert.match(src, /\$\{pickers\}\$\{since\}\$\{calendar\(every, clvById\)\}\$\{k\.html\}/);
});
