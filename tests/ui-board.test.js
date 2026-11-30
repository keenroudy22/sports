'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
globalThis.KRCore = require('../site/core.js');
const { model: M } = require('../site/app.js');
const source = fs.readFileSync('site/app.js', 'utf8');
const footballSource = fs.readFileSync('site/app-football-game.js', 'utf8');

test('positive spread comparisons remain research when below the two-point filter', () => {
  const row={id:'spread',title:'IU -7.5',gameId:'CFB-1',league:'CFB',market:'point spread',side:'away',line:-7.5,odds:-102,book:'DraftKings',state:'open',kickoff:'2099-01-01T00:00:00Z',observedAt:new Date().toISOString(),grade:{chance:.518,needs:.505,edge:1.3,tier:'pass',calibrated:true,thin:false}};
  const line=M.lineVM(row);
  assert.equal(M.hasValue(line),false);
  assert.equal(M.onBoard(line),true);
  assert.match(source,/spreadRows = collapse\(current\.filter/);
  assert.match(source,/Spread comparisons/);
  assert.match(source,/not extra Best Bets/);
  assert.match(source,/modeledSpreads = spreadRows\.filter\(vm => isNum\(vm.chance\) && isNum\(vm.edge\)\)/);
  assert.match(source,/modeledSpreads\.slice\(0,3\)\.map/);
  assert.match(source,/No current spread has both a fresh price and a model estimate to compare/);
});

test('model-only support requires a saved for-direction fact', () => {
  const pick={modelLean:true,reason:'Defensive starters are out.',why:'Defensive starters are out.'};
  assert.deepEqual(M.whyLines(pick),[]);
  assert.deepEqual(M.whyLines({...pick,reasoning:{context:['Both teams rank in the top 10 for pace.'],cautions:['Defensive starters are out.']}}),['Both teams rank in the top 10 for pace.']);
});

test('Good-to prices and current quotes retain the published cutoff', () => {
  const now=Date.parse('2026-10-07T12:00:00Z');
  const pick={gameId:'NFL-1',market:'total points',direction:'over',line:49.5,odds:-110,book:'FanDuel',
    cutoffOdds:-119,cutoffLine:49.5,cutoffBoundary:51.5,kickoff:'2026-10-08T00:00:00Z'};
  const row={...pick,state:'open',observedAt:'2026-10-07T11:30:00Z'};
  assert.equal(M.goodTo(pick),'Still a bet down to -119 at 49.5');
  assert.equal(M.latestPickQuote(pick,[row],now).inside,true);
  assert.equal(M.latestPickQuote(pick,[{...row,odds:-120}],now).inside,false);
  assert.equal(M.latestPickQuote(pick,[{...row,line:51.5}],now).inside,false);
  assert.equal(M.latestPickQuote(pick,[{...row,observedAt:'2026-10-06T00:00:00Z'}],now),null);
  assert.equal(M.latestPickQuote(pick,[{...row,line:53.5}],now).pastLine,true);
  assert.equal(M.latestPickQuote(pick,[{...row,odds:-120}],now).pastPrice,true);
});

test('moneyline prices ignore legacy zero-point line boundaries but retain the odds limit', () => {
  const now=Date.parse('2026-10-22T16:00:00Z');
  const pick={gameId:'NFL-1',market:'moneyline',marketType:'moneyline',direction:'away',line:0,
    odds:130,book:'DraftKings',cutoffOdds:116,cutoffLine:0,cutoffBoundary:-.5,
    kickoff:'2026-10-23T00:15:00Z'};
  const row={...pick,state:'open',observedAt:'2026-10-22T15:55:00Z'};
  assert.equal(M.latestPickQuote(pick,[row],now).inside,true);
  assert.equal(M.latestPickQuote(pick,[{...row,odds:115}],now).inside,false);
});

test('history and defense cannot manufacture Model support below the price bar', () => {
  const hurst = { chance: .52, needs: .533, edge: -1.3, clearsPrice: false };
  assert.equal(M.matchupSignals(hurst, true, true), 2);
  assert.equal(M.matchupSignals({...hurst, clearsPrice:true}, true, true), 3);
  assert.match(M.researchPrice(hurst), /Kook’n chance 52%\. Break-even win rate 53%\. Price check did not pass/);
  assert.match(footballSource, /x\.r\.clearsPrice === true/);
  assert.match(footballSource, /History only · our chance does not beat this price/);
});

test('Upset Watch explains the book cut and computes the price threshold', () => {
  assert.equal(M.upsetChanceLine({ modelChance: .57, marketChanceNoVig: .45, odds: 114 }),
    'Kook’n gives them 57% to win. The book implies 45% after removing its margin. At +114, they need to win 46.7% of the time to break even.');
  assert.match(M.upsetChanceLine({ modelChance: .55, marketChanceNoVig: .5, odds: -110 }),
    /At -110, they need to win 52\.4% of the time to break even\./);
});

test('a research price check matches the exact market, side, number, book and fresh quote', () => {
  const now=Date.parse('2026-10-07T12:00:00Z');
  const row={gameId:'CFB-1',athleteId:'9',stat:'passYds',market:'passing yards',direction:'under',line:211.5,odds:-110,book:'FanDuel'};
  const line={...row,state:'open',observedAt:'2026-10-07T11:00:00Z',grade:{chance:.58}};
  assert.equal(M.priceMatch(row,[line],now),line);
  for(const changed of [{line:210.5},{direction:'over'},{book:'DraftKings'},{odds:-115},{observedAt:'2026-10-06T00:00:00Z'}])
    assert.equal(M.priceMatch(row,[{...line,...changed}],now),null);
  assert.match(M.averageGap(167.1,[50,36,43,11].map(x=>x*266.3/35)),/167.1.*266.3.*Wide range/);
  assert.equal(M.averageGap(35,[30,40]),'');
});

test('the research board admits only current open priced rows before kickoff', () => {
  const now = Date.parse('2026-10-06T20:00:00Z');
  const base = { state: 'open', odds: -110, book: 'FanDuel', kickoff: '2026-10-07T00:00:00Z' };
  assert.equal(M.onBoard(base, now), true);
  for (const row of [{ ...base, state: 'closed' }, { ...base, odds: null }, { ...base, book: null }, { ...base, kickoff: '2026-10-06T19:00:00Z' }]) assert.ok(!M.onBoard(row, now));
  assert.match(source, /filter\(vm => onBoard\(vm, now\) && inLeague\(vm\)\)/, 'Research admits only open priced rows before kickoff');
  assert.match(source, /const current = rows\.filter\(vm => vm\.age\.kind === 'fresh' \|\| vm\.age\.kind === 'aging'\)/, 'Research retains the four-hour current-quote filter');
});

test('best price compares books at the exact same line only', () => {
  const row = { id: 'r', title: 'P over 224.5 passing yards', athleteId: '9', gameId: 'CFB-1', market: 'passYds', line: 224.5,
    odds: -114, book: 'FanDuel', state: 'open', kickoff: '2099-01-01T00:00:00Z', observedAt: new Date().toISOString(),
    books: [{ book: 'FanDuel', line: 224.5, odds: -114 }, { book: 'DraftKings', line: 224.5, odds: -105 }, { book: 'theScore Bet', line: 199.5, odds: 120 }],
    grade: { chance: 0.56, needs: 0.533, edge: 2.7, tier: 'lean', calibrated: true } };
  const vm = M.lineVM(row);
  assert.deepEqual([vm.bestBook, vm.bestOdds, vm.booksCount], ['DraftKings', -105, 2]);
  assert.deepEqual(vm.otherLines, [{ book: 'theScore Bet', line: 199.5, odds: 120 }]);
});

test('provider identity stays internal while the board uses the separate display name', () => {
  const row = { id: 'r2', title: 'A at B over 50.5', gameId: 'CFB-2', market: 'total points', direction: 'over', line: 50.5,
    odds: -110, book: 'ESPN BET', displayBook: 'theScore Bet', state: 'open', kickoff: '2099-01-01T00:00:00Z', observedAt: new Date().toISOString(),
    books: [{ book: 'ESPN BET', displayBook: 'theScore Bet', line: 50.5, odds: -110 }],
    bestSameLine: { book: 'ESPN BET', displayBook: 'theScore Bet', odds: -110 }, grade: {} };
  const vm = M.lineVM(row);
  assert.equal(vm.book, 'theScore Bet');
  assert.equal(vm.bestBook, 'theScore Bet');
  assert.equal(vm.src.book, 'ESPN BET');
});

test('Best bet matching requires the same game, player, stat and side', () => {
  const pick = { gameId: 'NFL-1', athleteId: '9', market: 'rec', direction: 'over' };
  assert.equal(M.officialKey(pick), M.officialKey({ gameId: 'NFL-1', athleteId: '9', market: 'receptions', direction: 'OVER' }));
  for (const row of [
    { gameId: 'NFL-2', athleteId: '9', market: 'rec', direction: 'over' },
    { gameId: 'NFL-1', athleteId: '8', market: 'rec', direction: 'over' },
    { gameId: 'NFL-1', athleteId: '9', market: 'recYds', direction: 'over' },
    { gameId: 'NFL-1', athleteId: '9', market: 'rec', direction: 'under' },
  ]) assert.notEqual(M.officialKey(pick), M.officialKey(row));
});

test('a defense rank colors only when it supports or works against the side of the bet', () => {
  assert.equal(M.defenseVerdict('soft', 'under', 4), 'opposes');
  assert.equal(M.defenseVerdict('tough', 'under', 4), 'supports');
  assert.equal(M.defenseVerdict('soft', 'OVER', 4), 'supports');
  assert.equal(M.defenseVerdict('tough', 'over', 4), 'opposes');
  assert.equal(M.defenseVerdict('soft', 'over', 2), null, 'three games minimum');
  assert.equal(M.defenseVerdict('neutral', 'over', 9), null);
  assert.match(source, /defenseWords\(teams, opp\.id, data\.pos, stat, league, side\)/, 'ticket hit charts pass the bet side');
});

test('every core helper the page calls exists, so Today redraws once the full record loads', () => {
  const missing = [...new Set([...source.matchAll(/(?<![\w.$])C\.([A-Za-z_$][\w$]*)/g)].map(m => m[1]))].filter(n => !(n in globalThis.KRCore));
  assert.deepEqual(missing, []);
  assert.match(source, /if \(C\.parseRoute\(location\.hash\)\.view === 'today'\) render\(true\)/);
});

test('the college defense file name keeps its .json extension and cannot climb directories', () => {
  const m = source.match(/String\(teams\.defenseFile\)\.replace\((\/.+?\/gi), ''\)/);
  assert.ok(m, 'defense file sanitizer present');
  const re = eval(m[1]);
  assert.equal('teams/CFB-defense.json'.replace(re, ''), 'teams/CFB-defense.json');
  assert.ok(!'../../x.json'.replace(re, '').includes('..'));
});

test('a published team moneyline below the current price margin has no live endorsement', () => {
  const pick = {marketType:'moneyline', priceMarginHold:true};
  const hold = M.pickHold(pick, []);
  assert.equal(M.afterPostingWords(hold), 'Pass at the posted price under my current price rule.');
  assert.equal(M.pickHold({...pick, result:'loss'}, []), null);
});
