'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
globalThis.KRCore = require('../site/core.js');
const { model: M } = require('../site/app.js');

test('Today shortcuts keep their scroll destination through the app router', () => {
  for (const anchor of ['today-card','today-climb','today-posted-straights']) {
    assert.deepEqual(M.resolve('#'+anchor),{view:'today',anchor});
  }
  assert.deepEqual(M.resolve('#cbb-picks'),{view:'today',anchor:'cbb-picks',league:'CBB'});
  assert.equal(M.resolve('#not-a-posted-ticket').anchor,undefined);
  for (const hash of ['#copy', '#tail']) assert.deepEqual(M.resolve(hash), { view: 'copy' });
});

test('legacy route table lands on an equivalent preview view', () => {
  const table = [
    ['', 'today'], ['#sports', 'today'], ['#digest', 'today'], ['#board', 'research'], ['#board/props', 'research'],
    ['#board/favorites', 'research'], ['#lines', 'research'], ['#props', 'research'], ['#trends', 'research'],
    ['#stats', 'research'], ['#stats/defense', 'research'], ['#charts', 'research'], ['#players', 'research'],
    ['#defense', 'research'], ['#edges', 'research'], ['#edges?sport=NBA', 'research'], ['#games', 'games'], ['#scores/NHL', 'games'], ['#sport/NBA', 'games'],
    ['#results', 'record'], ['#model', 'record'], ['#tools', 'join'], ['#responsible', 'join'], ['#more', 'join'], ['#parlays', 'ticket'],
    ['#climb', 'climb'], ['#record/climb', 'climb'], ['#join', 'join'], ['#lab', 'record'], ['#record/trials', 'record'],
  ];
  for (const [hash, view] of table) assert.equal(M.resolve(hash).view, view, hash);
});

test('shared legacy filters survive route resolution', () => {
  const players = M.resolve('#stats?stat=recYds&sample=last5&date=next&position=WR&q=Bijan&sport=NFL');
  assert.equal(players.mode, 'players');
  assert.deepEqual({ stat: players.ctx.chartStat, sample: players.ctx.chartWindow, day: players.ctx.chartDay, pos: players.ctx.chartPos, q: players.ctx.researchQuery, league: players.ctx.league },
    { stat: 'recYds', sample: 'last5', day: 'next', pos: 'WR', q: 'Bijan', league: 'NFL' });
  const trends = M.resolve('#trends?stat=rushYds&sample=last10&date=today&rate=90&kind=main&q=Henry&sport=NFL');
  assert.deepEqual({ stat: trends.ctx.trendStat, sample: trends.ctx.trendWindow, day: trends.ctx.trendDay, rate: trends.ctx.trendRate, kind: trends.ctx.trendKind, q: trends.ctx.researchQuery },
    { stat: 'rushYds', sample: 'last10', day: 'today', rate: '90', kind: 'main', q: 'Henry' });
});

test('bare Research preserves the old news desk and legacy player searches land on Search', () => {
  assert.equal(M.resolve('#research').mode, 'news');
  assert.equal(M.resolve('#research?type=props').mode, 'lines');
  assert.equal(M.resolve('#research?sort=edge&show=value&q=Bijan').mode, 'lines');
  assert.equal(M.resolve('#research/lines').mode, 'lines');
  assert.deepEqual({ mode: M.resolve('#research/milestones?sport=NBA').mode, league: M.resolve('#research/milestones?sport=NBA').league },
    { mode: 'milestones', league: 'NBA' });
  assert.deepEqual({ mode: M.resolve('#edges').mode, show: M.resolve('#edges').show, sort: M.resolve('#edges').sort, league: M.resolve('#edges').league },
    { mode: 'lines', show: 'value', sort: 'edge', league: 'ALL' });
  assert.equal(M.resolve('#stats/search').sub, 'search');
  assert.equal(M.resolve('#stats/players').sub, 'search');
  assert.equal(M.resolve('#stats?stat=recYds&sample=last5&q=Bijan').sub, null,
    'a copied matchup-chart filter reopens Matchups, not the Search list');
});

test('canonical table rewrites legacy pages and never rewrites public deep links', () => {
  const table = [
    ['#board/props', '#research/lines?type=props'], ['#board/favorites', '#research/lines?sort=edge'],
    ['#trends', '#research/trends'], ['#scores/NHL', '#games/live?sport=NHL'],
    ['#results', '#record'], ['#model', '#record/model'], ['#responsible', '#join'], ['#more', '#join'], ['#record/climb', '#climb'],
  ];
  for (const [oldHash, nextHash] of table) assert.equal(M.canonical(M.resolve(oldHash)), nextHash, oldHash);
  for (const hash of ['#pick/a/b', '#game/CFB-1', '#player/NFL/9', '#team/CFB/3']) assert.equal(M.canonical(M.resolve(hash)), null, hash);
});

test('Results defaults to all sports and preserves only an explicit sport filter', () => {
  assert.deepEqual(M.resolve('#record'), { view: 'record', tab: 'official', anchor: null, league: null });
  assert.deepEqual(M.resolve('#record/calendar?sport=CFB'), { view: 'record', tab: 'official', anchor: 'calendar', league: 'CFB' });
  for (const tab of ['chef', 'double', 'fun', 'all']) assert.deepEqual(M.resolve(`#record/${tab}?sport=NFL`), { view: 'record', tab, anchor: null, league: 'NFL' });
  assert.equal(M.canonical(M.resolve('#results?sport=CFB')), '#record?sport=CFB');
});

test('player-prop navigation follows every supported sport instead of falling back to NFL', () => {
  for (const sport of ['NFL', 'CFB', 'NBA', 'CBB']) {
    assert.equal(M.propSport(sport), sport);
    assert.equal(M.propsHref(sport), `#research/players?sport=${sport}`);
  }
  assert.equal(M.propsHref('ALL'), '#research/players?sport=NFL');
  assert.equal(M.propsHref('NHL'), '#research/players?sport=NFL');
});
