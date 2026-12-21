'use strict';
/* Copy the card (owner, Dec 21): only plays someone can still bet, the Chef's Pick first, tickets last. */
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const source = fs.readFileSync('site/app-copy.js', 'utf8');
const a = source.indexOf('const copyRows = '), b = source.indexOf('const copyPage = ', a);
assert.ok(a > 0 && b > a);
const C = { isParlay: p => Boolean(p.legs), isLadder: p => Boolean(p.ladder), dayOf: t => t.slice(0, 10), countsPublic: p => p.public !== false,
  pickState: p => ({ word: p.word || 'Open' }) };
const copyRows = new Function('C', 'isChefPick', 'etDay', 'pickHold', `${source.slice(a, b)}; return copyRows;`)(C, p => Boolean(p.chef), () => '2026-12-21', p => p.held || null);
const NOW = Date.parse('2026-12-21T18:00:00Z');
const play = (id, extra = {}) => ({ id, kickoff: '2026-12-21T23:00:00Z', ...extra });

test('only bettable plays are listed, best first', () => {
  const rows = copyRows([
    play('ticket', { legs: [{ title: 'A' }], kickoff: '2026-12-21T19:00:00Z' }), play('straight'), play('chef', { chef: true }),
    play('started', { kickoff: '2026-12-21T17:59:00Z' }), play('graded', { result: 'win' }), play('tomorrow', { kickoff: '2026-12-22T23:00:00Z' }),
    play('moved', { word: 'Line moved' }), play('pulled', { status: 'withdrawn' }), play('held', { held: { word: 'x' } }), play('hidden', { public: false }), play('climb', { ladder: {} }),
    play('unposted-ticket', { community: true, legs: [{ title: 'A' }] }), play('posted-ticket', { community: true, posted: true, legs: [{ title: 'A' }] }),
  ], NOW).map(p => p.id);
  assert.deepEqual(rows, ['chef', 'straight', 'ticket', 'posted-ticket']);
});
