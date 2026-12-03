'use strict';
/* Kitchen Ticket website (OWNER-DECISIONS 2026-10-07 item 22): the pure model the ticket uses, the team panel port and
   the player page's Under review state. */
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const C = require('../site/core.js');
globalThis.KRCore = C;
const { model: M } = require('../site/app.js');
const source = fs.readFileSync('site/app.js', 'utf8');
const playerSource = fs.readFileSync('site/app-player.js', 'utf8');

test('teamPanel matches ticket_kit.team_panel for every stored NFL and college colour pair', () => {
  const fixture = JSON.parse(fs.readFileSync('tests/fixtures/team-panels.json', 'utf8'));
  const college = JSON.parse(fs.readFileSync('data/team-colors-cfb.json', 'utf8')).teams;
  const norm = c => { const v = String(c || '').trim().toLowerCase().replace('#', ''); return v.length === 6 ? '#' + v : ''; };
  const pairs = new Set([...Object.values(college).map(t => `${norm(t.color)}|${norm(t.alternateColor)}`),
    ...Object.values(fixture.nfl).map(([c, a]) => `${norm(c)}|${norm(a)}`)]);
  assert.ok(pairs.size > 300);
  for (const key of pairs) {
    const [primary, alternate] = key.split('|');
    assert.deepEqual(M.teamPanel(primary || null, alternate || null).map(c => c.toUpperCase()), fixture.panels[key].map(c => c.toUpperCase()), key);
  }
  assert.deepEqual(M.teamPanel('#cc0033').map(c => c.toUpperCase()).slice(0, 1), ['#9F0028'], 'Arizona red darkens x0.78');
  assert.equal(M.teamPanel('#c3993f', '#091f3f')[0].toUpperCase(), '#091F3F', 'FIU gold is a banned hue: navy');
});

test('the bet line, unit and name come from the pick fields', () => {
  assert.deepEqual(M.betParts({ displayTitle: 'TK King OVER 49.5 receiving yards', athleteId: '1', market: 'recYds', direction: 'over', line: 49.5 }),
    { kind: 'prop', name: 'TK King', bet: 'OVER 49.5', unit: ['REC', 'YDS'] });
  assert.deepEqual(M.betParts({ displayTitle: 'Arizona at West Virginia under 61', marketType: 'total', direction: 'under', line: 61 }).bet, 'UNDER 61');
  const spread = M.betParts({ displayTitle: 'Texas A&M -16.5 vs Kentucky', marketType: 'spread', direction: 'home', line: -16.5 },
    { home: { abbr: 'TA&M' }, away: { abbr: 'UK' } });
  assert.equal(spread.bet, 'TA&M −16.5');
  assert.deepEqual(M.betParts({ displayTitle: 'Old Player OVER 50.5 receiving yards', kind: 'props', marketType: 'total' }).bet, 'OVER 50.5', 'old rows without athleteId');
  assert.ok(M.betSize(M.betParts({ displayTitle: 'X UNDER 179.5 passing yards', athleteId: '1', market: 'passYds', direction: 'under', line: 179.5 })) < 68);
  assert.equal(M.nameSize('TK King'), 35);
  assert.ok(M.nameSize('Marcellous Hawkins Jr.') <= 27, 'long names drop to two lines at most');
});

test("the chef's lines are count-aware and use the build's last game day", () => {
  const night = { kickoff: '2026-10-07T23:30:00Z' }, noon = { kickoff: '2026-10-10T16:00:00Z' };
  assert.equal(M.ledeTitle([night], true), 'One for tonight.');
  assert.equal(M.ledeTitle([noon, night, night], true), 'Three for today.');
  assert.equal(M.ledeTitle([{ kickoff: '2026-10-13T00:15:00Z' }], false), 'One for Monday.');
  assert.equal(M.ledeTitle([], true), 'Nothing on the rail yet.');
  assert.equal(M.dateLine('2026-10-07T20:00:00Z', { day: '2026-10-05', wins: 0, losses: 1, pushes: 0 }), 'Wednesday, Oct 7.');
  assert.equal(M.dateLine('2026-10-07T20:00:00Z', null), 'Wednesday, Oct 7.');
  assert.equal(M.dateLine('2026-10-20T20:00:00Z', { day: '2026-10-05', wins: 2, losses: 1, pushes: 1 }), 'Tuesday, Oct 20.');
  assert.equal(M.dateLine('2026-10-07T20:00:00Z', { day: '2026-10-06' }), 'Wednesday, Oct 7. Tuesday results below.');
});

test('a settled slip prints the margin only when it agrees with the graded result', () => {
  const total = { marketType: 'total', direction: 'under', line: 48, result: 'loss', actual: 'Falcons 45, Saints 24' };
  assert.equal(M.resultLine(total), 'Final 45-24, missed by 21.');
  assert.equal(M.resultLine({ athleteId: '1', direction: 'over', line: 45.5, result: 'loss', actual: 'Marcellous Hawkins Jr.: 32 rushing yards' }), 'Had 32, missed by 13.5.');
  assert.equal(M.resultLine({ athleteId: '4869443', direction: 'over', line: 49.5, result: 'loss',
    actual: 'TK King: 0 receiving yards', resultDetail: '0 catches on 6 targets, 0 yards · missed by 49.5' }),
    '0 catches on 6 targets, 0 yards · missed by 49.5.');
  assert.equal(M.resultLine({ ...total, result: 'win' }), 'Final 45-24.', 'a book settlement that differs from the box score gets no margin');
  assert.equal(M.resultLine({ marketType: 'spread', direction: 'home', line: -3, result: 'win', actual: 'A 20, B 10' }), 'Final 20-10.');
  assert.equal(M.resultLine({ result: 'win' }), '');
});

/* The player page runs from the player bundle; load both files in one browser-shaped sandbox. */
const KEYS = ['cmp', 'att', 'passYds', 'passTD', 'int', 'sacks', 'car', 'rushYds', 'rushTD', 'rushLong', 'targets', 'rec', 'recYds', 'recTD', 'recLong',
  'rzTgt', 'i10Tgt', 'rzCar', 'i10Car', 'i5Car', 'scrambles', 'fumLost', 'fgm', 'fga', 'xpm', 'kPts', 'snaps', 'snapPct'];
const row = (event, date, opp, home, stats) => [event, date, 2026, 1, 2, '2229', opp, home, ...KEYS.map(k => stats[k] ?? null)];
const playerFiles = (held = true) => {
  const athlete = '4870883', game = { id: 'CFB-1', league: 'CFB', kickoff: '2026-10-07T23:30:00Z', state: 'pre', season: 2026, completed: false,
    market: { spread: -6.5 }, home: { id: '2229', abbr: 'FIU', name: 'FIU', color: '#091f3f', alt: '#c3993f' }, away: { id: '166', abbr: 'NMSU', name: 'New Mexico St', color: '#7e141b', alt: '#231f20' } };
  const line = side => ({ id: `l-${side}`, gameId: 'CFB-1', athleteId: athlete, stat: 'passYds', market: 'passing yards', title: `JJ Kohl ${side} 261.5 passing yards`,
    direction: side, line: 261.5, odds: -114, book: 'FanDuel', state: 'open', observedAt: '2026-10-07T17:37:00Z', kickoff: game.kickoff,
    grade: held ? null : { chance: 0.57, needs: 0.533, edge: 3.7, calibrated: true, view: 'lean', projection: 270.1 },
    ...(held && side === 'over' ? { roleSuspect: true, roleHold: 'workload', recentFull: [50, 36, 43], recentVolume: 'att', gradeNote: 'Projection under review' } : {}) });
  return {
    'data/app/players/CFB.json': { keys: KEYS, shards: 128, season: 2026, players: [[athlete, 'JJ Kohl', 'QB', '2229', 'FIU', '2026-09-26', 4]] },
    [`data/app/players/CFB/${Number(athlete) % 128}.json`]: { keys: KEYS, players: { [athlete]: { name: 'JJ Kohl', pos: 'QB', rows: [
      row('e1', '2026-09-05', '58', 0, { cmp: 31, att: 50, passYds: 301, passTD: 1, int: 2 }), row('e2', '2026-09-12', '2084', 1, { cmp: 21, att: 36, passYds: 367, passTD: 3, int: 0 }),
      row('e3', '2026-09-19', '2226', 0, { cmp: 22, att: 43, passYds: 262, passTD: 0, int: 3 }), row('e4', '2026-09-26', '2341', 1, { cmp: 6, att: 11, passYds: 135, passTD: 1, int: 1 })] } } },
    'data/app/teams/CFB.json': { teams: { 2229: { abbr: 'FIU', name: 'FIU', color: '#091f3f', fbs: true }, 166: { abbr: 'NMSU', name: 'New Mexico St', fbs: true } }, defense: { rows: {} } },
    'data/app/today.json': { games: [game], picks: [] },
    'data/app/lines.json': { files: { NFL: 'lines-NFL.json', CFB: 'lines-CFB.json' } },
    'data/app/lines-CFB.json': { league: 'CFB', lines: [line('over'), line('under')] },
    'data/app/games/CFB-1.json': { forecast: { players: { home: { players: [{ id: athlete, att: [23.7, 15, 32], passYds: [167.1, 110, 230], ...(held ? { underReview: ['att', 'passYds', 'cmp'] } : {}) }] } } } },
  };
};
const playerPage = async (held, change = null, league = 'CFB', stat = null, core = C, query = '') => {
  const files = playerFiles(held);
  if (change) change(files);
  const el = () => ({ innerHTML: '', options: [], value: '', dataset: {}, classList: { toggle() {}, add() {}, remove() {} }, querySelector: () => null, querySelectorAll: () => [], setAttribute() {}, focus() {} });
  class FixedDate extends Date { constructor(...a) { super(...(a.length ? a : [Date.parse('2026-10-07T18:00:00Z')])); } static now() { return Date.parse('2026-10-07T18:00:00Z'); } }
  const sandbox = { module: { exports: {} }, exports: {}, KRCore: core, KRLive: require('../site/live.js'), KRPersonal: require('../site/personal.js'),
    location: { hash: '#player/CFB/4870883', origin: 'http://localhost', pathname: '/' }, history: { state: null, replaceState() {} },
    document: { hidden: true, body: el(), activeElement: null, querySelector: () => el(), querySelectorAll: () => [], createElement: el, head: { appendChild() {} }, addEventListener() {} },
    localStorage: { getItem: () => null, setItem: () => {} }, matchMedia: () => ({ matches: false }),
    fetch: async url => files[url] ? { ok: true, json: async () => JSON.parse(JSON.stringify(files[url])) } : { ok: false, status: 404, json: async () => ({}) },
    console, URL, URLSearchParams, Intl, Date: FixedDate, Math, Map, Set, Promise, JSON, setTimeout, clearTimeout, setInterval, clearInterval };
  sandbox.globalThis = sandbox; sandbox.self = sandbox; sandbox.window = sandbox;
  vm.runInNewContext(source, sandbox, { filename: 'site/app.js' });
  vm.runInNewContext(playerSource, sandbox, { filename: 'site/app-player.js' });
  const api = sandbox.module.exports;
  const params = [stat ? `stat=${stat}` : '', query].filter(Boolean).join('&');
  return api.views.player(api.model.resolve(`#player/${league}/4870883${params ? '?' + params : ''}`));
};

/* Every number my formula put in the fixture. None of them belongs on a player page (owner, Dec 3). */
const FORMULA = ['23.7', '167.1', '270.1', '57%', '57.0%', '53.3%', '3.7', 'My average', 'I have', 'clears my price', 'Kook’n projection', 'Kook’n chance', 'Kook’n projects', 'Projection vs line', 'under review'];
const noProjection = (page, label) => { for (const banned of FORMULA) assert.ok(!page.toLowerCase().includes(banned.toLowerCase()), `${label}: ${banned}`); };

test('a player page shows the book line, both prices and his games, and never my projection', async () => {
  const pass = files => { for (const row of files['data/app/lines-CFB.json'].lines) row.grade = { ...row.grade, view: 'pass', tier: 'pass', chanceDisplay: null, raw: 0.39 }; };
  for (const [label, held, change] of [['a lean', false, null], ['a pass', false, pass], ['a projection that failed its check', true, null]]) {
    const page = await playerPage(held, change);
    noProjection(page, label);
    assert.match(page, /<small>Book line<\/small><b class="num">261\.5<\/b>/, label);
    assert.match(page, /Both sides <b class="num">−114<\/b> at FanDuel\./, label);
    assert.match(page, /<small>Season average<\/small><b class="num">266\.3<\/b>/, label);
    assert.doesNotMatch(page, /UNAVAILABLE|My play/, `${label}: he is not hurt and I have not posted him`);
    assert.match(page, /class="kt-hero kt-order"/);
    assert.match(page, /<table class="kt-log">/);
    assert.match(page, /<button type="button" data-set="pstat:passYds" aria-pressed="true">/);
  }
});

/* A play of mine on JJ Kohl, as today.json stores it. */
const kohl = (extra = {}) => ({ id: 'CFB-mine', league: 'CFB', gameId: 'CFB-1', athleteId: '4870883', player: 'JJ Kohl', market: 'passYds', title: 'JJ Kohl over 254.5 passing yards',
  direction: 'over', line: 254.5, odds: -105, book: 'DraftKings', riskUnits: 1.5, kickoff: '2026-10-07T23:30:00Z', publishedAt: '2026-10-07T13:00:00Z', posted: true, status: 'active', projection: 270.1, ...extra });
const postKohl = extra => files => { files['data/app/today.json'].picks = [kohl(extra)]; };

test('a football player page leads with my posted play: its line, price, book and stake, and no projection', async () => {
  const page = await playerPage(false, postKohl());
  noProjection(page, 'posted');
  assert.match(page, /<a class="player-mine" href="#pick\/CFB-mine"><span>My play<\/span><b>Over 254\.5 <i class="num">-105<\/i><\/b><small>DraftKings · 1\.5u ›<\/small><\/a>/);
  assert.ok(page.indexOf('class="player-mine"') < page.indexOf('kt-player-numbers'), 'above the numbers');
  assert.match(page, /Book line<\/small><b class="num">261\.5[\s\S]*Both sides <b class="num">−114<\/b> at FanDuel\./, 'the book\'s line now stays its own number');
  /* The stored row can be graded on the other side (my formula had Kelce under while I posted over 4.5). */
  const argued = await playerPage(false, files => {
    postKohl({ line: 261.5, odds: -118, book: 'FanDuel' })(files);
    const [over, under] = files['data/app/lines-CFB.json'].lines;
    files['data/app/lines-CFB.json'].lines = [{ ...under, odds: -102, pair: { over: -125, under: -102 }, grade: { ...over.grade, edge: 12 } }];
  });
  assert.match(argued, /Over, last 5<\/small><b class="num">3 of 4/, 'the page reads on the side I posted');
  assert.match(argued, /3 of 4 over 261\.5/);
  assert.match(argued, /Over <b class="num">−125<\/b> at FanDuel, Under <b class="num">−102<\/b> at FanDuel\./);
  assert.doesNotMatch(argued, /Under, last 5|under 261\.5/);
});

test('a withdrawn, never-posted, graded, started or other-game play is not shown as my play', async () => {
  for (const change of [{ status: 'withdrawn' }, { posted: false }, { result: 'win' }, { kickoff: '2026-10-07T17:00:00Z' }, { athleteId: '1' }, { market: 'rushYds' }, { gameId: 'CFB-2' }])
    assert.doesNotMatch(await playerPage(false, postKohl(change)), /player-mine/, JSON.stringify(change));
});

test('Last 20 graphs the full football sample in order on a shared line scale', async () => {
  const page = await playerPage(false, files => {
    const player = files[`data/app/players/CFB/${4870883 % 128}.json`].players['4870883'];
    player.rows = Array.from({ length: 22 }, (_, i) => row(
      `game-${i}`, `2026-09-${String(i + 1).padStart(2, '0')}`, '58', 1,
      { att: 30, passYds: i === 2 ? 500 : i < 12 ? 280 : 220 }
    ));
  }, 'CFB', 'passYds', C, 'sample=last20&line=261.5&direction=over');
  const charts = [...page.matchAll(/<figure class="kt-chart".*?<\/figure>/gs)].map(match => match[0]);
  assert.equal(charts.length, 2);
  for (const chart of charts) {
    assert.equal([...chart.matchAll(/class="col"/g)].length, 10);
    assert.match(chart, /class="line" style="bottom:58\.6px"><span>261\.5<\/span>/);
  }
  assert.match(charts[0], /Games 1–10 of 20/);
  assert.match(charts[0], /10 of 10 over 261\.5/);
  assert.match(charts[1], /Games 11–20 of 20/);
  assert.match(charts[1], /0 of 10 over 261\.5/);
});

test('football All games chart counts only the ten bars it displays', async () => {
  const page = await playerPage(false, files => {
    const player = files[`data/app/players/CFB/${4870883 % 128}.json`].players['4870883'];
    player.rows = Array.from({ length: 12 }, (_, i) => row(
      `game-${i}`, `2026-09-${String(i + 1).padStart(2, '0')}`, '58', 1,
      { att:30, passYds:i < 2 ? 300 : 220 }
    ));
  }, 'CFB', 'passYds', C, 'sample=all&line=261.5&direction=over');
  const chart = page.match(/<figure class="kt-chart".*?<\/figure>/s)?.[0];
  assert.match(chart, /0 of 10 over 261\.5[\s\S]*Last 10 of 12 games shown/);
  assert.equal([...chart.matchAll(/class="col"/g)].length, 10);
});

test('an unavailable player keeps the reference line and history, marked as listed out', async () => {
  const page = await playerPage(false, files => {
    files['data/app/games/CFB-1.json'].teams = { home: { injuries: [{
      id: '4870883', name: 'JJ Kohl', position: 'QB', status: 'Out', depthRole: 'starter'
    }] } };
  });
  assert.match(page, /Unavailable · reference line/);
  assert.match(page, /UNAVAILABLE/);
  assert.match(page, /JJ Kohl is listed out\. The line is here for reference\./);
  assert.match(page, /Book line<\/small><b class="num">261\.5/);
  assert.match(page, /Reference line checked/);
  assert.match(page, /3 of 4 over 261\.5/);
  assert.doesNotMatch(page, /<p class="eyebrow">Current line<\/p>/);
  noProjection(page, 'listed out');
});

test('football opponent comparisons show the selected stat and observed workload', async () => {
  const fill = files => {
    files['data/app/games/CFB-1.json'].positionGames = {166: [{
      event: '987', date: '2026-10-01', team: 'VIS', players: [
        {name:'Visiting QB',position:'QB',stats:{rushYds:21,car:3,targets:0}},
        {name:'Visiting WR',position:'WR',stats:{rec:5,targets:7}}
      ]
    }]};
  };
  const html = await playerPage(false, fill, 'CFB', 'rushYds');
  assert.match(html, /Quarterbacks against New Mexico St/);
  assert.match(html, /Visiting QB<span>Snaps — · Carries 3 · Targets 0/);
  assert.match(html, /class="y">21<\/td>/);
  assert.doesNotMatch(html, /Visiting WR/);
  assert.match(html, /college-football\/boxscore\/_\/gameId\/987/);
});

const NBA_KEYS = ['pts','reb','ast','fg3m','pra','pa','pr','ra','min','fgm','fga','ftm','fta','stl','blk','tov','plusMinus'];
const stirtz = files => {
  const points = [0,0,2,7,8,11,9,16,12,11], minutes = [1,2,11,25,28,26,12,22,24,29];
  const nbaRow = (i) => [`40190${900+i}`, `2026-${i < 6 ? '09' : '10'}-${String(10+i).padStart(2,'0')}`, 2027, 0, 2, '25', String(100+i), i%2, `OP${i}`,
    ...NBA_KEYS.map(k => k === 'pts' ? points[i] : k === 'reb' ? (i === 9 ? 5 : 1) : k === 'ast' ? (i > 6 ? 2 : 0) : k === 'fg3m' ? (i > 4 ? 2 : 0) : k === 'min' ? minutes[i] : 0)];
  const prop = {athleteId:'4870883',eventId:'401909965',stat:'pts',line:7.5,side:'under',over:-102,under:-130,book:'FanDuel',kickoff:'2026-10-08T23:00:00Z',sourceAt:'2026-10-07T17:30:00Z',teamName:'Oklahoma City Thunder',projection:{value:6.4,low:3.1,high:9.9},favorite:true,currentRole:{games:3,minutes:[22,24,29]}};
  Object.assign(files, {
    'data/app/players/NBA.json': { keys:NBA_KEYS, shards:32, season:2027, players:[['4870883','Bennett Stirtz','G','25','OKC','2026-10-19',10]] },
    [`data/app/players/NBA/${4870883 % 32}.json`]: { keys:NBA_KEYS, players:{'4870883':{name:'Bennett Stirtz',pos:'G',rows:points.map((_,i)=>nbaRow(i))}} },
    'data/app/nba.json': { games:[{id:'NBA-401909965',providerId:'401909965',kickoff:'2026-10-08T23:00:00Z',status:'scheduled',teams:{away:{id:'25',abbreviation:'OKC',name:'Oklahoma City Thunder'},home:{id:'22',abbreviation:'POR',name:'Portland Trail Blazers'}}}] },
    'data/app/today.json': { games:[], picks:[{id:'NBA-mine',league:'NBA',gameId:'NBA-401909965',athleteId:'4870883',player:'Bennett Stirtz',market:'pts',title:'Bennett Stirtz over 7.5 points',line:7.5,direction:'over',odds:101,book:'DraftKings',riskUnits:1,kickoff:'2026-10-08T23:00:00Z',publishedAt:'2026-10-07T17:00:00Z',posted:true,status:'active',projection:11.2}] },
    'data/app/nba-props.json': { rows:[prop] },
    'data/app/games/NBA-401909965.json': {positionGames:{22:[{date:'2026-10-06',event:'401900001',team:'DET',defenders:['Portland Center'],players:[
      {name:'Detroit Guard',position:'G',stats:{pts:12,reb:0,min:24}},
      {name:'Detroit Forward',position:'F',stats:{pts:22,reb:9,min:31}}
    ]}]}},
  });
  return prop;
};

test('NBA player page ties a posted prop to last 5, season, minutes and the full game log, with no projection', async () => {
  const page = await playerPage(false, stirtz, 'NBA', 'pts');
  assert.match(page, /Guards against Portland Trail Blazers/);
  assert.match(page, /Detroit Guard<\/th><td class="y">12<\/td><td>24<\/td>/);
  assert.doesNotMatch(page, /Detroit Forward/);
  assert.match(page, /Portland Center/);
  const boards = await playerPage(false, stirtz, 'NBA', 'reb');
  assert.match(boards, /Detroit Guard<\/th><td class="y">0<\/td><td>24<\/td>/);
  assert.doesNotMatch(boards, /player-mine/, 'a points play is not a rebounds play');
  assert.match(page, /Bennett Stirtz/);
  assert.match(page, /<a class="player-mine" href="#pick\/NBA-mine"><span>My play<\/span><b>Over 7\.5 <i class="num">\+101<\/i><\/b><small>DraftKings · 1u ›<\/small><\/a>/);
  assert.match(page, /<p class="eyebrow">Posted line<\/p>/);
  assert.match(page, /Book line<\/small><b class="num">7\.5/);
  assert.match(page, /Over, last 5<\/small><b class="num">5 of 5/, 'my over, not the side my formula liked');
  assert.match(page, /Over, season<\/small><b class="num">6 of 10/);
  assert.match(page, /Season average<\/small><b class="num">7\.6/);
  assert.match(page, /<b>Over [−-]102<\/b> · <b>Under [−-]130<\/b> at FanDuel · (?:checked|earlier quote)/, 'the price now keeps its own book');
  assert.match(page, /6 of 10 over 7\.5 in the games shown/);
  const chart = page.split('<figure class="kt-chart"')[1].split('</figure>')[0];
  assert.equal((chart.match(/class="col"/g) || []).length, 10);
  assert.match(chart, /OP0[\s\S]*OP9/);
  assert.match(page, /22 \/ 24 \/ 29 minutes/);
  assert.match(page, /Trend windows/);
  assert.match(page, /100% · 5\/5/);
  assert.match(page, /60% · 6\/10/);
  assert.match(page, /Minutes trend/);
  assert.match(page, /Line against averages[\s\S]*Book[\s\S]*L5 avg[\s\S]*L10 avg[\s\S]*Season/);
  assert.match(page, /Official box scores/);
  assert.doesNotMatch(page, /6\.4|3\.1|9\.9|11\.2|projection|Kook’n (?:chance|projects)/i);
});

test('an NBA player page keeps my play in view from any book\'s link, and a moved line never borrows its prices', async () => {
  const change = edit => files => edit(stirtz(files), files);
  const linked = await playerPage(false, stirtz, 'NBA', 'pts', C, 'line=7.5&direction=over&book=FanDuel&game=NBA-401909965');
  assert.match(linked, /player-mine[\s\S]*Over 7\.5 <i class="num">\+101<\/i><\/b><small>DraftKings/);
  assert.match(linked, /<b>Over 7\.5 [−-]102<\/b> at FanDuel/);
  const moved = await playerPage(false, change(prop => { prop.line = 9.5; prop.over = 120; prop.under = -150; }), 'NBA', 'pts');
  assert.match(moved, /Book line<\/small><b class="num">7\.5/);
  assert.match(moved, /The line is 9\.5 now\. <b>Over \+120<\/b> · <b>Under [−-]150<\/b> at FanDuel/, 'the new number is named beside its prices');
  const both = await playerPage(false, change((prop, files) => { files['data/app/nba-props.json'].rows.unshift({ ...prop, line: 8.5, over: 130, under: -160, book: 'BetMGM', sourceAt: '2026-10-07T17:50:00Z' }); }), 'NBA', 'pts');
  assert.doesNotMatch(both, /The line is|BetMGM/, 'a book still at my number is the one shown');
  for (const status of [{ posted: false }, { status: 'withdrawn' }, { result: 'void' }])
    assert.doesNotMatch(await playerPage(false, change((_, files) => Object.assign(files['data/app/today.json'].picks[0], status)), 'NBA', 'pts'), /player-mine|Posted line/, JSON.stringify(status));
});

test('CBB player page lets the reader check a book line against real games, with no projection', async () => {
  const keys = NBA_KEYS;
  const stats = [11,14,9,18,16], minutes = [25,29,27,32,31];
  const gameRow = i => [`40192${100+i}`, `2026-11-${String(2+i).padStart(2,'0')}`, 2027, 0, 2, '58', String(200+i), i%2, `OP${i}`,
    ...keys.map(k => k === 'pts' ? stats[i] : k === 'reb' ? 6 : k === 'ast' ? 4 : k === 'fg3m' ? 2 : k === 'pra' ? stats[i]+10 : k === 'pa' ? stats[i]+4 : k === 'pr' ? stats[i]+6 : k === 'ra' ? 10 : k === 'min' ? minutes[i] : 0)];
  const projection = {status:'ready',games:5,minutes:30.2,method:'60% recent and 40% season per-minute rate at recent median minutes',values:{pts:15.1,reb:6,ast:4,pra:25.1}};
  const fill = files => Object.assign(files, {
    'data/app/players/CBB.json': {keys,shards:64,season:2027,players:[['4870883','College Guard','G','58','USF','2026-11-06',5,projection]]},
    [`data/app/players/CBB/${4870883 % 64}.json`]: {keys,players:{'4870883':{name:'College Guard',pos:'G',rows:stats.map((_,i)=>gameRow(i)),projection}}},
    'data/app/cbb.json': {games:[{id:'CBB-401999999',kickoff:'2026-11-12T23:00:00Z',season:2027,teams:{away:{id:'58',abbreviation:'USF',name:'South Florida Bulls'},home:{id:'2603',abbreviation:'JOES',name:"Saint Joseph's Hawks"}}}]},
  });
  const page = await playerPage(false, fill, 'CBB', 'pts');
  assert.match(page, /College Guard/);
  assert.match(page, /Set chart line/);
  assert.match(page, /data-input="playerLine"/);
  assert.match(page, /Season average<\/small><b class="num">13\.6/);
  assert.match(page, /mens-college-basketball\/boxscore/);
  const typed = await playerPage(false, fill, 'CBB', 'pts', C, 'line=13.5&direction=over');
  assert.match(typed, /Chart line<\/small><b class="num">13\.5[\s\S]*Over, last 5<\/small><b class="num">3 of 5/);
  assert.match(typed, /13\.5<span class="line-lab-tag">Chart<\/span>/, 'a typed number is never called a book line');
  assert.doesNotMatch(typed, /Book line|class="kt-prices"><b>Over|player-mine/);
  for (const html of [page, typed]) assert.doesNotMatch(html, /15\.1|30\.2|projection|projected|baseline|60% recent/i);
});

test('basketball game logs use the chart market, sample, minutes and exact side', async () => {
  const keys = ['min', 'fg3m', 'pra'];
  const sample = [[20,1,10], [26,2,15], [27,3,20], [28,null,null], [29,0,9], [30,4,30]];
  for (const [league, stat, label, line, column] of [
    ['NBA','fg3m','Threes',2,1], ['CBB','pra','Pts + reb + ast',15,2]
  ]) {
    const count = league === 'NBA' ? 32 : 64;
    const change = files => {
      files[`data/app/players/${league}/${4870883 % count}.json`] = { keys, season:2027,
        directory:{'4870883':['58','USF']}, players:{'4870883':{name:'Example Player',pos:'G',rows:sample.map((values, i) =>
          [String(401900000 + i), `2026-09-0${i + 1}`, 2027, 0, 2, '58', '4', i%2, `OP${i}`, ...values])}} };
    };
    const page = await playerPage(false, change, league, stat, C, `line=${line}&direction=under&sample=last5`);
    const log = page.match(/<table class="kt-log basketball-log">[\s\S]*?<\/table>/)?.[0];
    assert.ok(log, league);
    assert.match(log, new RegExp(`<th scope="col">${label.replaceAll('+', '\\+')}</th><th scope="col">Min</th><th scope="col">U ${line}</th>`));
    assert.doesNotMatch(log, /OP0/);
    const rows = [...log.matchAll(/<tr><th scope="row">[\s\S]*?OP(\d)[\s\S]*?<td class="y">([^<]+)<\/td><td>([^<]+)<\/td><td class="log-result (\w+)">([^<]+)<\/td><\/tr>/g)];
    const outcomes = [['miss','Miss'],['hit','Hit'],['unknown','—'],['miss','Miss'],['push','Push']];
    assert.deepEqual(rows.map(r => r.slice(1)), outcomes.map(([outcome, word], i) => {
      const idx = 5-i, values = sample[idx];
      return [String(idx), String(values[column] ?? '–'), String(values[0]), outcome, word];
    }));
    assert.match(page, /1 of 4 under/);
    const noLine = await playerPage(false, change, league, stat, C, 'sample=last5');
    assert.doesNotMatch(noLine, /class="log-result/);
  }
});

test('a player page is a chart dashboard of what he has done against the line', async () => {
  const page = await playerPage(false);
  assert.match(page, /<section class="player-board"/);
  assert.match(page, /Cleared line[\s\S]*Missed line/);
  assert.match(page, /Trend windows[\s\S]*75% · 3\/4[\s\S]*Results against 261\.5\. What happened before, not a chance\./);
  assert.match(page, /Attempts trend/);
  assert.match(page, /Line against averages[\s\S]*Book[\s\S]*L5 avg[\s\S]*L10 avg[\s\S]*Season/);
  assert.doesNotMatch(page, /class="kt-paper"/, 'player research is a chart dashboard, not a ticket');
  assert.match(page, /<details class="plain-fold kt-player-detail"[^>]*><summary>Averages and matchup<\/summary>/);
});

test('a matchup deep link keeps the exact football line and direction on the chart', async () => {
  const page = await playerPage(false, null, 'CFB', 'passYds', C, 'line=199.5&direction=under');
  assert.match(page, /<small>Chart line<\/small><b class="num">199\.5<\/b>/);
  assert.match(page, /199\.5 line/);
  assert.match(page, /stay below nearby numbers/);
  assert.doesNotMatch(page, /Break-even win rate|57\.0%/);
});

test('a football chart link keeps the selected book even when another has a stronger edge', async () => {
  const quote = (files, book) => {
    const rows = files['data/app/lines-CFB.json'].lines;
    rows.push({ ...rows[0], id: 'other-book', odds: -102, book, grade: { ...rows[0].grade, edge: 9 } });
  };
  const link = 'line=261.5&direction=over&book=FanDuel';
  const page = await playerPage(false, files => quote(files, 'DraftKings'), 'CFB', 'passYds', C, link);
  assert.match(page, /Book line<\/small><b class="num">261\.5[\s\S]*Both sides <b class="num">−114<\/b> at FanDuel\./);
  assert.doesNotMatch(page, /at DraftKings|−102/);
  const missing = await playerPage(false, null, 'CFB', 'passYds', C, 'line=261.5&direction=over&book=DraftKings');
  assert.match(missing, /<small>Chart line<\/small><b class="num">261\.5/);
  assert.match(missing, /Reference line · price unverified/);
  assert.doesNotMatch(missing, /at FanDuel|−114/);
  const oneSide = files => { files['data/app/lines-CFB.json'].lines = [{ ...files['data/app/lines-CFB.json'].lines[1], odds: -120, pair: { over: 102, under: -120 } }]; };
  assert.match(await playerPage(false, oneSide, 'CFB', 'passYds', C, link), /Over <b class="num">\+102<\/b> at FanDuel, Under <b class="num">−120<\/b> at FanDuel\./,
    'the over link finds its own price even when the stored row is the under');
});

test('a football chart never uses a different game’s same-book quote', async () => {
  const anotherGame = files => {
    const games = files['data/app/today.json'].games;
    const kickoff = '2026-10-08T23:30:00Z';
    games.push({ ...games[0], id: 'CFB-2', kickoff, away: { id:'33', abbr:'OTHER', name:'Other opponent' } });
    const quotes = files['data/app/lines-CFB.json'].lines;
    quotes.push({ ...quotes[0], gameId:'CFB-2', kickoff, odds:-120 });
  };
  const query = 'line=261.5&direction=over&book=FanDuel&game=CFB-2';
  const page = await playerPage(false, anotherGame, 'CFB', 'passYds', C, query);
  assert.match(page, /Other opponent/);
  assert.match(page, /Over <b class="num">−120<\/b> at FanDuel\./);
  assert.doesNotMatch(page, /−114/);
  const missing = await playerPage(false, null, 'CFB', 'passYds', C, query);
  assert.match(missing, /<small>Chart line<\/small><b class="num">261\.5/);
  assert.doesNotMatch(missing, /at FanDuel/);
});

test('the player line ladder compares nearby thresholds without presenting them as offered markets', async () => {
  const page = await playerPage(false);
  const lab = page.split('<section class="line-lab"')[1].split('</section>')[0];
  assert.match(lab, /What-if research[\s\S]*Line ladder/);
  assert.match(lab, /211\.5[\s\S]*236\.5[\s\S]*261\.5<span class="line-lab-tag">Book<\/span>[\s\S]*286\.5[\s\S]*311\.5/);
  assert.match(lab, /261\.5[\s\S]*75%<span>3\/4<\/span>/, 'the real line uses the stored four-game history');
  assert.match(lab, /How often he got there\. These are not offered lines or prices\./);
  assert.equal((lab.match(/line-lab-tag/g) || []).length, 1, 'only the captured line is called a book line');
});

test('a held projection stays out of the line ladder while history remains available', async () => {
  const page = await playerPage(true);
  const lab = page.split('<section class="line-lab"')[1].split('</section>')[0];
  assert.match(lab, /Line ladder/);
  assert.doesNotMatch(lab, /Kook’n projects|167\.1|270\.1/);
});

test('a player without a current line leads with useful history instead of an unavailable betting grid', async () => {
  const page = await playerPage(false, files => {
    files['data/app/lines-CFB.json'].lines = [];
    const shard = files[`data/app/players/CFB/${4870883 % 128}.json`].players['4870883'];
    shard.firstQuarter = [{ eventId: 'e4', date: '2026-09-26', season: 2026, seasonType: 2, opp: '2341', stats: { cmp: 3, att: 6, passYds: 48, car: 1, rushYds: 4 } }];
  });
  assert.match(page, /<p class="eyebrow">Season snapshot<\/p>/);
  assert.match(page, /Season average<\/small><b class="num">266\.3[\s\S]*Last 5 average<\/small><b class="num">266\.3[\s\S]*Season high<\/small><b class="num">367[\s\S]*Games recorded<\/small><b class="num">4/);
  assert.match(page, /Historical stats are available\.[\s\S]*No current book line has been captured/);
  assert.match(page, /Trend windows[\s\S]*Recorded-game averages for each window/);
  assert.match(page, /Attempts trend/);
  assert.doesNotMatch(page, /<small>(?:Book|Chart) line<\/small>|at FanDuel|kt-bars[^"]*"[^>]*><div class="line"/, 'no book line is invented');
  assert.match(page, /class="line-lab"[\s\S]*These are not offered lines or prices/);
  noProjection(page, 'no line');
});

/* A soft pass defense for NMSU (rank 3 of 3), so an unheld over reads "supports the over". */
const softDefense = files => {
  files['data/app/teams/CFB.json'].teams['2'] = { abbr: 'XYZ', name: 'Other', fbs: true };
  files['data/app/teams/CFB.json'].defense = { rows: { 166: { g: 5, QB: { passYds: 300 } }, 2229: { g: 5, QB: { passYds: 200 } }, 2: { g: 5, QB: { passYds: 150 } } } };
};

test('the matchup sentence follows the side on the page, and a player listed out gets no verdict and no one-sided price', async () => {
  const clean = await playerPage(false, softDefense);
  assert.match(clean, /NMSU allows 300 pass yds a game<\/b>[\s\S]*That helps the over\./);
  assert.match(clean, /Line against averages[\s\S]*Opp vs pos[\s\S]*300/);
  const under = await playerPage(false, files => { softDefense(files); postKohl({ direction: 'under' })(files); });
  assert.match(under, /NMSU allows 300 pass yds a game<\/b>[\s\S]*That hurts the under\./);
  const held = await playerPage(false, files => {
    softDefense(files);
    files['data/app/games/CFB-1.json'].teams = { home: { injuries: [{ id: '4870883', name: 'JJ Kohl', status: 'Doubtful' }] } };
    files['data/app/lines-CFB.json'].lines[0].priceSuspect = true;      // the over's price failed: only the under is left
  });
  assert.match(held, /NMSU allows 300 pass yds a game/, 'the matchup fact stays');
  assert.doesNotMatch(held, /That helps|That hurts/);
  assert.match(held, /Main line <b class="num">261\.5<\/b> at FanDuel\./);
  assert.doesNotMatch(held, /Under <b class="num">/, 'one side alone would read as a lean');
});

test('held words are shared by the Today ticket and the play page', () => {
  assert.equal(M.heldWords({ kind: 'qb' }), 'No usable projection: the quarterback role is not established in the model.');
  assert.equal(M.heldWords({ kind: 'workload', recentFull: [9, 7, 8], volume: 'targets' }),
    'No usable projection: the workload estimate is far below his last three full games (9, 7 and 8 targets).');
  assert.equal(M.heldWords({ kind: 'price' }), 'That price failed our checks. No current price comparison is shown.');
  assert.match(M.heldWords({ kind: 'role' }), /doesn't match his recent full games/);
  assert.equal(M.heldShort({ kind: 'qb' }), 'Projection unavailable.');
  assert.deepEqual(M.holdOf([{ roleSuspect: true, priceSuspect: true, roleHold: 'qb' }]), { kind: 'qb' });
  assert.deepEqual(M.holdOf([{ priceSuspect: true }]), { kind: 'price' });
  assert.equal(M.holdOf([{ odds: -110 }]), null);
  assert.match(source, /: hold \? heldShort\(hold\)/, 'the ticket');
  assert.match(source, /class="kt-held-felt">[^\n]*\$\{esc\(heldWords\(hold\)\)\}/, 'the play page');
});

test('the split panel never draws two teams of one hue as one slab', () => {
  const [a, b] = M.splitColours({ away: { color: '#00338d', alt: '#c60c30' }, home: { color: '#003594', alt: '#ffd100' } });
  const gap = (x, y) => Math.hypot(...[1, 3, 5].map(i => parseInt(x.slice(i, i + 2), 16) - parseInt(y.slice(i, i + 2), 16)));
  assert.ok(gap(a, b) >= 72, `${a} vs ${b}`);
  assert.deepEqual(M.splitColours({ away: { color: '#cc0033', alt: '#003366' }, home: { color: '#eaaa00', alt: '#002855' } }).map(c => c.toUpperCase()),
    ['#9F0028', '#002855'], 'distinct teams keep their own panels');
});

test('long two-line names stay at 24 px or less so they clear the matchup row', () => {
  assert.ok(M.nameSize('Nyck Harbor') <= 24, 'uppercase Harbor must not be sized as a one-line 44px name');
  assert.ok(M.nameSize('Marvin Harrison-Washington') <= 24);
  assert.ok(M.nameSize('Marcellous Hawkins Jr.') <= 24);
  assert.equal(M.nameSize('TK King'), 35);
});

test('NFL player Q1 panel preserves zero/negative and unknown, excludes other seasons, and does not borrow full-game values', async () => {
  const page = await playerPage(true, files => {
    for (const key of Object.keys(files)) {
      if (key.includes('CFB')) files[key.replaceAll('CFB', 'NFL')] = JSON.parse(JSON.stringify(files[key]).replaceAll('CFB','NFL'));
    }
    const index = files['data/app/players/NFL.json']; index.shards = 32;
    const source = files[`data/app/players/NFL/${4870883 % 128}.json`];
    files[`data/app/players/NFL/${4870883 % 32}.json`] = source;
    source.players['4870883'].firstQuarter = [
      {eventId:'e1',date:'2026-09-05',season:2026,seasonType:2,opp:'166',stats:{car:1,rushYds:-2,rec:0,recYds:0,att:0,cmp:0,passYds:0},source:'https://www.espn.com/nfl/boxscore/_/gameId/e1',checkedAt:'2026-09-06T12:00:00Z'},
      {eventId:'e2',date:'2026-09-12',season:2026,seasonType:2,opp:'166',stats:{rec:1,recYds:7},source:'https://www.espn.com/nfl/boxscore/_/gameId/e2',checkedAt:'2026-09-13T12:00:00Z'},
      {eventId:'old',date:'2025-09-05',season:2025,seasonType:2,opp:'166',stats:{rushYds:999},source:'https://www.espn.com',checkedAt:'2025-09-06T12:00:00Z'},
      {eventId:'future',date:'2026-12-01',season:2026,seasonType:2,opp:'166',stats:{rushYds:888},source:'https://www.espn.com',checkedAt:'2026-12-02T12:00:00Z'}];
  }, 'NFL');
  const q1 = page.split('id="first-quarter"')[1].split('</section>')[0];
  assert.ok(page.indexOf('Game log') < page.indexOf('id="first-quarter"'), 'the full-game log comes before the niche first-quarter block');
  assert.match(q1,/2 of 4 selected games available/);
  assert.match(q1,/Rushing · 1Q average/);
  assert.match(q1,/Yards: 1 game · carries: 1 game/);
  assert.match(q1,/Coverage &amp; sources/);
  assert.equal((q1.match(/scope="row"/g) || []).length, 4, "full selected season includes unavailable games");
  assert.match(q1,/>-2</);
  assert.match(q1,/>0</);
  assert.match(q1,/>–</);
  assert.doesNotMatch(q1,/999|888|301|367/);
  assert.match(q1,/Missing stats show a dash, never zero/);
  assert.doesNotMatch(q1,/projection|probabilit/i);
});

 test('NFL quarter tabs and chart use passing splits without full-game lines or projections', async () => {
  const page = await playerPage(false, files => {
    for (const key of Object.keys(files)) if (key.includes('CFB')) files[key.replaceAll('CFB','NFL')] = JSON.parse(JSON.stringify(files[key]).replaceAll('CFB','NFL'));
    files['data/app/players/NFL.json'].shards=32;
    const shard=files[`data/app/players/NFL/${4870883 % 128}.json`];files[`data/app/players/NFL/${4870883 % 32}.json`]=shard;
    shard.players['4870883'].firstQuarter=[
      {eventId:'e1',date:'2026-09-05',season:2026,seasonType:2,opp:'166',stats:{att:8,cmp:5,passYds:40,car:1,rushYds:3},source:'https://www.espn.com',checkedAt:'2026-09-06T12:00:00Z'},
      {eventId:'e2',date:'2026-09-12',season:2026,seasonType:2,opp:'166',stats:{att:11,cmp:7,passYds:80,car:0,rushYds:0},source:'https://www.espn.com',checkedAt:'2026-09-13T12:00:00Z'}];
  }, 'NFL', 'q1_passYds', { ...C, LABEL: Object.fromEntries(Object.entries(C.LABEL).filter(([key]) => !key.startsWith('q1_'))) });
  assert.match(page,/data-set="pstat:q1_passYds" aria-pressed="true"/);
  assert.match(page,/data-set="pstat:q1_cmp"/);assert.match(page,/data-set="pstat:q1_att"/);
  const sheet=page.split('aria-labelledby="line-h"')[1].split('id="first-quarter"')[0];
  assert.match(sheet,/1Q pass yds · history/);
  assert.match(sheet,/1Q pass yds: 40, 80, not recorded, not recorded/);
  assert.doesNotMatch(sheet,/against the .* line|My average for this game|I have over|Tonight.s line/);
  assert.match(page,/Passing · 1Q average/);
  assert.doesNotMatch(page,/13 TD, 5 INT|167.1/);
 });

test('quarter trend shared controls survive canonical navigation and reload', () => {
  const route=M.resolve('#trends?sport=NFL&period=1Q&stat=passYds&sample=last5&date=today&rate=90');
  const url=M.canonical(route);
  const reload=M.resolve(url);
  assert.equal(reload.ctx.trendPeriod,'1Q');
  assert.equal(reload.ctx.trendStat,'passYds');
  assert.equal(reload.ctx.trendWindow,'last5');
  assert.equal(reload.ctx.trendDay,'today');
  assert.equal(reload.ctx.trendRate,'90');
});
