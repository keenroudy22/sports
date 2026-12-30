'use strict';
/* NFL and college football matchup pages. */
(function (root, factory) {
  root.KRFootballGame = factory;
})(typeof globalThis !== 'undefined' ? globalThis : this, function (ctx) {
  const { C, esc, head, section, teamDirectory, get, indexGames, withLive, defenseRows, projCard, headshot, bookLabel, ago,
    oddsText, isNum, watchButton, liveStamp, STAT_WORD, favSpread, pctText, modelRecord, gamePlays, propTeams, ticketPlayers, setPlayExtras, injuryList } = ctx;
  const FOOTBALL_GAME_CSS = `.kt-why .vs { grid-template-columns: auto 1fr 1fr auto; font-size: 15px; }
.kt-why .vs .num { font-variant-numeric: tabular-nums; }
.kt-drivers { margin: 12px 0 0; padding: 0; list-style: none; display: grid; gap: 8px; }
.kt-drivers li { display: grid; grid-template-columns: 18px minmax(0, 1fr); gap: 8px; font: 500 15px/1.45 var(--font-body); }
.kt-drivers li::before { content: '↑'; color: var(--kookd); font-weight: 700; text-align: center; }
.kt-drivers li.against::before { content: '↓'; color: var(--burnt-text); }
.kt-drivers li small { display: inline; color: var(--dim); font-size: 13px; }
.kt-drivers li.mk { display: block; font: 700 12px/1 var(--font-display); letter-spacing: .12em; text-transform: uppercase; color: var(--dim); margin: 10px 0 2px; }
.kt-drivers li.mk::before { content: none; }
.kt-why:focus { outline: none; }
.kt-why, .section[id] { scroll-margin-top: 64px; }
.kt-why-note { margin-top: 12px; padding: 10px 12px; border-left: 3px solid var(--burnt); background: var(--burnt-soft); font: 500 14px/1.4 var(--font-body); }
.kt-why-foot { margin-top: 12px; font: 500 14px/1.45 var(--font-body); color: var(--dim); }
.bonus-card { background: linear-gradient(145deg, var(--kookd-soft), transparent 55%), var(--felt); }
.bonus-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px 20px; }
.bonus-player { display: flex; align-items: center; gap: 10px; }
.bonus-total { font: 700 30px/1 var(--font-display); color: var(--kookd); }
.bonus-targets { padding: 0; margin: 12px 0 10px; list-style: none; }
.bonus-targets li { border: 1px solid var(--line); border-radius: var(--radius-sm); padding: 10px 12px; background: var(--felt-night); }
.bonus-metric { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 4px 12px; }
.bonus-sources a { display: inline-block; padding: 6px 0; }
`;
  if (typeof document !== 'undefined' && document.head && document.createElement && !(document.getElementById && document.getElementById('kr-football-game-css'))) {
    const style = document.createElement('style'); style.id = 'kr-football-game-css'; style.textContent = FOOTBALL_GAME_CSS; document.head.appendChild(style);
  }
  /* ---------- game page ---------- */
  const MATCHUP = [['QB', 'passYds'], ['RB', 'rushYds'], ['WR', 'recYds'], ['TE', 'recYds']];
  const HARD_INJURY = /out|doubtful|suspension|reserve|inactive/i;
  /* A depth role's actual season usage (snaps, volume with coverage, red-zone and inside-10 work, TDs), as the old site showed. */
  const roleUsageText = (u, subject) => {
    if (!u) return '';
    const labels = { car: 'carries', tgt: 'targets', att: 'pass attempts' };
    const vol = Object.entries(u.volume || {}).map(([k, v]) => v == null ? `${labels[k] || k} unavailable` : `${C.fixed(v)} ${labels[k] || k} (${(u.coverage || {})[k] ?? u.games}/${u.games} games observed)`);
    const red = /^(RB|FB)$/.test(u.group) ? ['red-zone carry', 'red-zone carries'] : u.group === 'QB' ? ['red-zone pass attempt', 'red-zone pass attempts'] : ['red-zone target', 'red-zone targets'];
    const scoring = [u.redZone == null ? 'Red-zone data unavailable' : `${u.redZone} ${red[u.redZone === 1 ? 0 : 1]} in ${u.redZoneGames} of ${u.redZoneObserved ?? u.games} observed games`];
    if (u.inside10 != null) scoring.push(`${u.inside10} inside the 10`);
    if (u.touchdowns != null) scoring.push(`${u.touchdowns} TD${u.touchdowns === 1 ? '' : 's'} (${u.touchdownObserved ?? u.games}/${u.games} games observed)`);
    return `<p class="small" style="margin-top:6px"><b>${esc(subject)}</b> · ${Math.round(100 * (u.snapPct || 0))}% snaps${vol.length ? ` · ${esc(vol.join(' · '))}` : ''}<br><span class="muted">${esc(scoring.join(' · '))}</span></p>`;
  };
  const espnGame = g => `https://www.espn.com/${g.league === 'NFL' ? 'nfl' : 'college-football'}/game/_/gameId/${encodeURIComponent(String(g.id).split('-').slice(1).join('-'))}`;
  /* What this defense gives a position, in words: "Rams give up the 5th most catches to tight ends (5.1 a game)". */
  const GROUP_WORD = { QB: 'quarterbacks', RB: 'running backs', WR: 'receivers', TE: 'tight ends' };
  const nth = n => `${n}${n % 100 > 10 && n % 100 < 14 ? 'th' : { 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th'}`;
  const allowedWords = (rows, team, pos, stat) => {
    const group = C.POS_GROUP[pos], rank = group && C.rankOf(rows, team.id, group, stat);
    if (!rank || !STAT_WORD[stat]) return '';
    const most = rank.rank > rank.of / 2, place = most ? rank.of - rank.rank + 1 : rank.rank, middle = place > rank.of / 3;
    return `${team.name || team.abbr} allow ${C.fixed(rank.value)} ${STAT_WORD[stat]} a game to ${GROUP_WORD[group]}, ${middle ? 'about average' : `${place === 1 ? 'the' : nth(place)} ${most ? 'most' : 'fewest'}`}.`;
  };
  const rangeWords = (g, range) => {
    if (!range || !Array.isArray(range.margin)) return '';
    const side = v => v < 0 ? `${g.away.abbr} by ${C.fixed(Math.abs(v), 1)}` : v > 0 ? `${g.home.abbr} by ${C.fixed(v, 1)}` : 'a tie';
    return `80% range: ${side(range.margin[0])} to ${side(range.margin[1])}${Array.isArray(range.total) ? `; total ${C.fixed(range.total[0], 0)} to ${C.fixed(range.total[1], 0)} points` : ''}.`;
  };

  const GARBAGE = 'Garbage-time risk: spread 21+.';
  const anchored = (id, html) => html.replace('<section class="section">', `<section class="section" id="${id}">`);
  const firstQuarterStats = (players, teams) => {
    if (!players?.length) return '';
    const stats = [['rushYds', 'Rushing yards'], ['recYds', 'Receiving yards'], ['rec', 'Receptions'],
      ['passYds', 'Passing yards'], ['cmp', 'Completions'], ['att', 'Pass attempts'], ['car', 'Carries']];
    const average = values => values.reduce((sum, value) => sum + value, 0) / values.length;
    const round1 = value => C.fixed(value, 1);
    const groups = stats.map(([key, label]) => {
      const rows = players.map(player => {
        const games = player.logs.filter(row => isNum(row.stats[key]));
        return games.length ? { player, games, avg: average(games.map(row => row.stats[key])) } : null;
      }).filter(row => row && row.avg >= .5).sort((a, b) => b.avg - a.avg || a.player.name.localeCompare(b.player.name));
      if (!rows.length) return '';
      return `<details class="more-box"><summary>${esc(label)} · ${rows.length} players</summary>
        <div class="grid">${rows.map(({ player, games, avg }) => `<details class="card"><summary>
          <b>${esc(player.name)}</b> <span class="muted">${esc(player.team)}</span><br>
          <span class="small">Season avg <b>${round1(avg)}</b> · Last ${Math.min(5, games.length)} avg <b>${round1(average(games.slice(0, 5).map(row => row.stats[key])))}</b> · ${games.length} games</span>
          </summary><ul>${games.map(row => `<li>${esc(row.date)} · ${esc(teams?.teams?.[row.opp]?.abbr || '')} <b>${esc(row.stats[key])}</b></li>`).join('')}</ul></details>`).join('')}</div></details>`;
    }).join('');
    return anchored('first-quarter', section('1Q player stats', `<div class="grid">${groups}</div>`, '',
      'Regular season before kickoff. Open a stat to compare players by season average, then tap a player for the game log.'));
  };
  const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 });
  const bonusDate = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' });
  const contractBonuses = (game, rows) => {
    if (game.league !== 'NFL' || !rows?.length) return '';
    const cards = rows.map(row => {
      const team = String(game.home.id) === row.teamId ? game.home : game.away;
      const name = esc(row.player);
      const player = row.playerPage === false ? name : `<a href="#player/NFL/${esc(row.athleteId)}">${name}</a>`;
      const total = row.bonuses.reduce((sum, item) => sum + item.amount, 0);
      return `<article class="card bonus-card"><div class="bonus-head">
        <div class="bonus-player">${headshot('NFL', row.athleteId, '', team, team.abbr)}
          <div><h3>${player}</h3><p class="small muted">${esc(team.abbr)} · Pregame snapshot · ${esc(bonusDate.format(new Date(row.reportedOn)))}</p></div>
        </div><div><span class="small muted">Up to </span><b class="bonus-total num">${dollars.format(total)}</b></div></div>
        <ul class="grid three bonus-targets" role="list">${row.bonuses.map(item => `<li><div class="bonus-metric"><b>${esc(item.label)}</b><b class="num green">${dollars.format(item.amount)}</b></div>
          <div class="small muted">${item.before} of ${item.target} this season · <b>${item.target - item.before} more needed</b></div></li>`).join('')}</ul>
        <p class="small muted bonus-sources"><a href="${esc(row.termsSource)}" target="_blank" rel="noopener">Reported terms ↗</a> · <a href="${esc(row.statsSource)}" target="_blank" rel="noopener">Season totals ↗</a></p></article>`;
    }).join('');
    return anchored('contract-bonuses', section('Contract bonuses', `<div class="grid">${cards}</div>`, '<a class="more" href="#bonuses">All NFL bonuses →</a>',
      'Reported season incentives within reach going into this matchup.'));
  };
  /* "Why my number differs" (owner, Oct 7, item 28): my number, the book, the gap and every stored-data driver, by weight.
     The numbers each driver used stay in the JSON for tests; the sentence already carries them.
     A note appears only when a concrete flag fired. A stale line prints only the staleness line. Research, never a play. */
  const whySection = (g, why, final) => {
    if (!why || final) return '';
    const kind = `<span class="kt-kind">Research</span>`;
    if (why.stale) return `<section class="section kt-why" id="why" aria-labelledby="why-h"><div class="section-head"><h2 id="why-h">Why my number differs</h2>${kind}</div><p class="small muted">${esc(why.text)}</p></section>`;
    const markets = why.markets || { [why.kind]: why };
    const row = (label, block, ours, book) => !block ? '' : `<span class="k">${label}</span><span class="num">${esc(ours)}</span><span class="num">${esc(book)}</span><span class="num ${block.gap > 0 ? 'green' : 'red'}">${esc(C.signed(block.gap, 1))}</span>`;
    const table = `<div class="vs"><span class="h"></span><span class="h">My number</span><span class="h">Book${bookLabel((g.market || {}).book) ? ` (${esc(bookLabel(g.market.book))})` : ''}</span><span class="h">Gap</span>
      ${row('Spread', markets.spread, markets.spread ? C.modelSpread(g.home.abbr, g.away.abbr, markets.spread.ours) : '', markets.spread ? favSpread(g.home.abbr, g.away.abbr, -markets.spread.book) : '')}
      ${row('Total', markets.total, markets.total ? C.fixed(markets.total.ours, 1) : '', markets.total ? C.fixed(markets.total.book, 1) : '')}</div>`;
    const both = Boolean(markets.spread && markets.total);
    const list = Object.entries(markets).filter(([, b]) => b && (b.drivers || []).length).map(([k, b]) => `${both ? `<li class="mk" role="presentation">${k === 'spread' ? 'Spread' : 'Total'}</li>` : ''}${b.drivers.slice().sort((x, y) => y.weight - x.weight).map(d => `<li class="${d.direction > 0 ? 'for' : 'against'}"><span>${esc(d.text)}</span></li>`).join('')}`).join('');
    const flagged = Object.values(markets).flatMap(b => ((b || {}).drivers || []).filter(d => d.flag)).sort((x, y) => y.weight - x.weight)[0];
    return `<section class="section kt-why" id="why" aria-labelledby="why-h"><div class="section-head"><h2 id="why-h">Why my number differs</h2>${kind}</div>
      <div class="card">${table}${list ? `<ul class="kt-drivers">${list}</ul>` : '<p class="small muted" style="margin-top:10px">No stored driver explains this gap yet.</p>'}
      ${flagged ? `<p class="kt-why-note">${esc(flagged.text)}</p>` : ''}
      <p class="kt-why-foot">This is my projection against the book's line. It is research; best bets go through separate price checks.</p></div></section>`;
  };
  const game = async route => {
    const back = '<a class="back" href="#games">← Games</a>';
    let detail;
    try { detail = await get(`app/games/${route.id}.json`); } catch (e) {
      return head('', 'Game page not available', 'Game pages cover NFL and college football for games from about three days back to eight days ahead. <a href="#games/live">Live scores</a> cover every sport.', back);
    }
    const [today, teams, marketPlayers] = await Promise.all([
      get('app/today.json'),
      teamDirectory(detail.league),
      Array.isArray(detail.marketPlayers) ? detail.marketPlayers
        : get(`app/players/${detail.league}.json`).then(index => index.players || [], () => [])]);
    indexGames(today);
    const now = Date.now();
    const fromSlate = (today.games || []).find(x => x.id === detail.id) || {};
    const liveNow = withLive([{ ...fromSlate, ...detail }]);
    const g = liveNow.games[0];
    const model = { ...detail.v2, ...fromSlate.v2 };
    const final = Boolean(g.completed);
    const pregame = !final && g.state !== 'in' && Date.parse(g.kickoff) > now;
    const market = pregame || Date.parse(g.market?.retrievedAt) < Date.parse(g.kickoff) ? g.market : null;
    const m = market || {};
    const title = `${g.away.name || g.away.abbr} at ${g.home.name || g.home.abbr}`;
    setPlayExtras(today);
    /* today.json is a short window; the game's own file keeps its published plays. The newer Today row wins. */
    const byId = new Map([...(detail.picks || []), ...(today.picks || [])].filter(p => p && p.id).map(p => [p.id, p]));
    const picks = [...byId.values()].filter(p => p.posted !== false), own = picks.filter(p => String(p.gameId) === String(g.id) && p.status !== 'withdrawn' && !(p.legs || []).length);
    const injured = side => ((detail.teams || {})[side] || {}).injuries || [];
    const qbText = ['away', 'home'].flatMap(side => injured(side).filter(p => p.position === 'QB' && /out|doubtful|questionable|inactive/i.test(p.status || '')).map(p => `${p.name || p.player || g[side].abbr} is ${String(p.status).toLowerCase()}`)).join('. ');
    const why = detail.whyDiffer || fromSlate.whyDiffer || null;
    const priced = pregame && m.retrievedAt ? `<p class="small muted">${esc(bookLabel(m.book) || 'Book')} · checked ${esc(ago(m.retrievedAt))}</p>` : '';
    const header = projCard(pregame ? g : { ...g, market: null }, { big: true, link: false, projection: g.statusWord ? null : model, extra: priced }) + (qbText ? `<p class="caution">QB news: ${esc(qbText)}.</p>` : '');
    const actions = `<div class="btn-row" style="margin:18px 0 4px">${watchButton({ type: 'game', key: 'game:' + g.id, title, league: g.league, href: '#game/' + g.id, kickoff: g.kickoff })}
      <a class="btn small" href="#team/${esc(g.league)}/${esc(g.away.id)}">${esc(g.away.name || g.away.abbr)} page</a><a class="btn small" href="#team/${esc(g.league)}/${esc(g.home.id)}">${esc(g.home.name || g.home.abbr)} page</a>
      <a class="btn small" href="${esc(espnGame(g))}" target="_blank" rel="noopener">ESPN ↗</a></div>`;

    /* The final: the box score up top, how my number did in the fold at the bottom. */
    let finalHtml = '', finalModel = '';
    if (final && detail.final) {
      const fin = detail.final, close = fin.close || {}, periods = fin.periods || {};
      const abbrOf = id => (((teams || {}).teams || {})[id] || {}).abbr || (String(id) === String(g.home.id) ? g.home.abbr : String(id) === String(g.away.id) ? g.away.abbr : id);
      const quarters = periods.home && periods.away ? `<div class="table-wrap"><table class="t"><thead><tr><th>Team</th>${periods.home.map((_, i) => `<th class="n">${i < 4 ? 'Q' + (i + 1) : 'OT'}</th>`).join('')}<th class="n">Final</th></tr></thead><tbody>
        <tr><td>${esc(g.away.abbr)}</td>${periods.away.map(v => `<td class="n">${esc(v)}</td>`).join('')}<td class="n"><b>${esc(fin.away)}</b></td></tr><tr><td>${esc(g.home.abbr)}</td>${periods.home.map(v => `<td class="n">${esc(v)}</td>`).join('')}<td class="n"><b>${esc(fin.home)}</b></td></tr></tbody></table></div>` : '';
      const grades = (detail.grades || []).filter(r => r.model === 'v2.0' || r.model === (model.model || 'v2.0'));
      const gr = grades[0];
      const word = r => r === 'W' ? '<b class="green">✓ right</b>' : r === 'L' ? '<b class="red">✗ wrong</b>' : r === 'P' ? 'push' : '–';
      const seenL = new Set();
      const leaders = ['passing', 'rushing', 'receiving'].flatMap(k => { const out = []; for (const p of (fin.leaders || []).filter(x => x.kind === k)) { if (out.length >= 2 || seenL.has(String(p.id))) continue; seenL.add(String(p.id)); out.push(p); } return out; }).map(p => `<tr><td><span class="with-art">${headshot(g.league, p.id, 'sm')}<span><a href="#player/${esc(g.league)}/${esc(p.id)}">${esc(p.name)}</a> <span class="muted tiny">${esc(abbrOf(p.team))} ${esc(p.pos || '')}</span></span></span></td><td class="small">${esc(Object.entries(p.line || {}).map(([k, v]) => `${v} ${(C.LABEL[k] || k).toLowerCase()}`).join(' · '))}</td></tr>`).join('');
      finalModel = `<div class="card">
        <div class="vs" style="grid-template-columns:auto 1fr 1fr 1fr;font-size:15px"><span class="h"></span><span class="h">I had</span><span class="h">Closing line</span><span class="h">Final</span>
          <span class="k">Score</span><span class="num">${isNum(model.away) ? `${esc(g.away.abbr)} ${esc(C.fixed(model.away, 0))}–${esc(C.fixed(model.home, 0))} ${esc(g.home.abbr)}` : '–'}</span><span class="muted">–</span><span class="num">${esc(g.away.abbr)} ${esc(fin.away)}–${esc(fin.home)} ${esc(g.home.abbr)}</span>
          <span class="k">Spread</span><span class="num">${esc(C.modelSpread(g.home.abbr, g.away.abbr, model.margin))}</span><span class="num">${esc(favSpread(g.home.abbr, g.away.abbr, close.spread))}</span><span class="num">${esc(C.modelSpread(g.home.abbr, g.away.abbr, fin.home - fin.away))}${gr ? ` · ${word(gr.side)}` : ''}</span>
          <span class="k">Total</span><span class="num">${esc(C.fixed(model.total))}</span><span class="num">${esc(C.fixed(close.total))}</span><span class="num">${esc(fin.home + fin.away)}${gr ? ` · ${word(gr.ou)}` : ''}</span></div>
        <p class="chart-cap">Right or wrong against the closing line${gr && gr.closerMargin != null ? `. My margin was ${gr.closerMargin ? 'closer than' : 'not closer than'} the line, my total ${gr.closerTotal ? 'closer than' : 'not closer than'} the line` : ''}. Model accuracy, not a betting result.</p></div>`;
      finalHtml = section('Box score', `${quarters ? `<div style="margin-top:12px">${quarters}</div>` : ''}
        ${leaders ? `<div class="table-wrap" style="margin-top:12px"><table class="t"><caption class="eyebrow" style="text-align:left;padding-bottom:6px">Leaders</caption><tbody>${leaders}</tbody></table></div>` : ''}
        ${/^https:\/\//.test(fin.source || '') ? `<p class="small" style="margin-top:8px"><a href="${esc(fin.source)}" target="_blank" rel="noopener">ESPN box score ↗</a></p>` : ''}`);
    }

    /* Model vs market. */
    const range = model.range || (detail.forecast || {}).range;
    const fav2 = isNum(model.winProb) ? (model.winProb >= 0.5 ? `${g.home.abbr} ${pctText(model.winProb)}` : `${g.away.abbr} ${pctText(1 - model.winProb)}`) : '–';
    const mFav = isNum(m.homeML) && isNum(m.awayML) ? (m.homeML <= m.awayML ? `${g.home.abbr} ${oddsText(m.homeML)}` : `${g.away.abbr} ${oddsText(m.awayML)}`) : m.homeML != null ? `${g.home.abbr} ${oddsText(m.homeML)}` : '–';
    const gap = (detail.marketRead || fromSlate.marketRead || {}).ourGap || {};
    const caution = g.fcs ? 'FBS vs FCS: my number is not reliable here.' : model.sparse ? 'Thin history: one of these teams has fewer than three games this season, so this forecast leans on last season and the league average.' : '';
    const gapWords = r => r && r.gapsThisLargeVsClose ? `${Number(r.gapsThisLargeVsClose[0]).toLocaleString('en-US')}–${Number(r.gapsThisLargeVsClose[1]).toLocaleString('en-US')}` : null;
    /* A bowl or playoff game whose rosters nobody has cleared: the check's state in place of my numbers. */
    const bowlHeld = Boolean(C.bowlCheckView(g)?.held);
    const modelBlock = bowlHeld ? `<div class="card">${C.bowlCheckHtml(g)}</div>` : `<div class="card"><div class="vs" style="grid-template-columns:auto 1fr 1fr;font-size:15px"><span class="h"></span><span class="h">Kook’n line</span><span class="h">${market ? `${pregame ? 'Book line' : 'Pregame book line'}${bookLabel(m.book) ? ` (${esc(bookLabel(m.book))})` : ''}` : 'No book line recorded'}</span>
      <span class="k">Score</span><span class="num">${esc(g.away.abbr)} ${esc(C.fixed(model.away))} – ${esc(g.home.abbr)} ${esc(C.fixed(model.home))}</span><span class="muted">–</span>
      <span class="k">Favorite</span><span class="num">${esc(fav2)}</span><span class="num">${esc(mFav)}</span>
      <span class="k">Spread</span><span class="num">${esc(C.modelSpread(g.home.abbr, g.away.abbr, model.margin))}</span><span class="num">${esc(favSpread(g.home.abbr, g.away.abbr, m.spread))}${isNum(m.spreadOdds) ? ` <span class="muted small">(${esc(g.home.abbr)} ${esc(oddsText(m.spreadOdds))})</span>` : ''}${m.spreadOpen != null && m.spreadOpen !== m.spread ? ` <span class="muted small">(opened ${esc(favSpread(g.home.abbr, g.away.abbr, m.spreadOpen))})</span>` : ''}</span>
      <span class="k">Total</span><span class="num">${esc(C.fixed(model.total))}</span><span class="num">${esc(C.fixed(m.total))}${isNum(m.overOdds) && isNum(m.underOdds) ? ` <span class="muted small">(O ${esc(oddsText(m.overOdds))} / U ${esc(oddsText(m.underOdds))})</span>` : ''}${m.totalOpen != null && m.totalOpen !== m.total ? ` <span class="muted small">(opened ${esc(m.totalOpen)})</span>` : ''}</span></div>
      ${pregame && !g.fcs && !C.bowlCheckView(g)?.adjusted ? C.teamLeanHtml(g.home.abbr, g.away.abbr, model.margin, m.spread, model.total, m.total) : ''}
      ${range ? `<p class="chart-cap">${esc(rangeWords(g, range))}</p>` : ''}
      ${gapWords(gap.margin) || gapWords(gap.total) ? `<p class="chart-cap">In past-season backtests, ${gapWords(gap.margin) ? `spread gaps at least this large went ${gapWords(gap.margin)} against the closing line` : ''}${gapWords(gap.margin) && gapWords(gap.total) ? ', and ' : ''}${gapWords(gap.total) ? `total gaps went ${gapWords(gap.total)}` : ''}. Not a live record, and a gap is not a bet. <a href="#record/model">Model record →</a></p>` : ''}
      ${caution ? `<p class="caution" style="margin-top:6px">${esc(caution)}</p>` : ''}${why && !final ? `<p class="small" style="margin-top:8px"><a href="#game/${esc(g.id)}#why">Why my number differs ›</a></p>` : ''}</div>`;

    /* Next up after injuries (NFL depth charts). */
    let depthHtml = '';
    if (g.league === 'NFL' && pregame) {
      const cards = [];
      for (const side of ['away', 'home']) {
        const team = (detail.teams || {})[side] || {};
        const chart = team.depthChart;
        if (!chart || !(chart.positions || []).length) continue;
        const hurt = (team.injuries || []).filter(p => HARD_INJURY.test(p.status || '') && /^(QB|RB|FB|WR|TE)$/.test(p.position || ''));
        const out = new Set(hurt.map(p => String(p.id)));
        for (const slot of chart.positions || []) for (const player of slot.players || []) {
          if ((player.availability || {}).unavailable) out.add(String(player.id));
        }
        for (const h of hurt) {
          const slot = chart.positions.find(pos => pos.players.some(p => String(p.id) === String(h.id)));
          if (!slot) continue;
          const i = slot.players.findIndex(p => String(p.id) === String(h.id));
          const next = slot.players.slice(i + 1).find(p => !out.has(String(p.id)));
          if (!next) continue;
          const order = slot.players.map((p, k) => `<a class="pill${out.has(String(p.id)) ? ' bad' : String(p.id) === String(next.id) ? ' good' : ''}" href="#player/NFL/${esc(p.id)}">${esc(slot.label)}${k + 1} ${esc(p.name)}${out.has(String(p.id)) ? ` · ${esc((p.availability || {}).status || 'OUT').toUpperCase()}` : String(p.id) === String(next.id) ? ' · NEXT UP' : ''}</a>`).join('');
          cards.push(`<div class="card"><p><span class="badge warn" style="margin:0">${esc(h.status)}</span> <b>${esc(h.name)}</b> <span class="small muted">${esc(h.injury || 'injury not listed')} · ${esc(g[side].abbr)}</span></p>
            <p class="small" style="margin-top:6px"><b>${esc(next.name)}</b> moves from ${esc(slot.label)}${slot.players.indexOf(next) + 1} to ${esc(slot.label)}${i + 1} on ESPN's listed order.</p>
            <div class="pill-row" style="margin:8px 0">${order}</div>
            ${(() => { const ev = (team.depthUsage || {})[String(h.id)]; if (!ev) return ''; return roleUsageText({ ...ev.roleUsage, group: ev.group }, `${g[side].abbr} ${ev.role} actual role this season (${(ev.roleUsage || {}).games} games)`) + (ev.playerUsage ? roleUsageText({ ...ev.playerUsage, group: ev.group }, `${next.name} himself this season (${ev.playerUsage.games} games)`) : ''); })()}</div>`);
        }
      }
      const checked = ['away', 'home'].map(side => (((detail.teams || {})[side] || {}).depthChart || {}).checkedAt).filter(Boolean).sort().pop();
      if (cards.length) depthHtml = section('Next up after injuries', `<div class="grid two">${cards.join('')}</div>`, '', `Depth chart and recent usage. Checked ${esc(checked ? ago(checked) : 'recently')}.`);
    }

    /* Player props: the book's line, both prices, and this season's games against that number. */
    const recent = detail.recentValues || {}, defRowsL = defenseRows(teams, g.league);
    const STATS = ['passYds', 'cmp', 'att', 'rushYds', 'car', 'rec', 'recYds'], onTicket = ticketPlayers(g.id, picks);
    const ORDER = { QB: ['passYds', 'cmp', 'att', 'rushYds'], RB: ['rushYds', 'car', 'rec', 'recYds'], WR: ['rec', 'recYds'], TE: ['rec', 'recYds'] };
    const orderOf = who => [...new Set([...(ORDER[C.POS_GROUP[who.pos]] || []), ...STATS])];
    const people = new Map();
    const person = (id, name, pos) => { const key = String(id); if (!people.has(key)) people.set(key, { id: key, name, pos, side: null, rows: new Map(), alts: [] }); return people.get(key); };
    for (const entry of marketPlayers) if (entry && entry[0]) {
      const side = ['away', 'home'].find(x => String(g[x].id) === String(entry[3]) || String(g[x].abbr).toLowerCase() === String(entry[4] || '').toLowerCase());
      if (side) person(entry[0], entry[1], entry[2]).side = side;
    }
    for (const side of ['away', 'home']) for (const p of ((((detail.forecast || {}).players || {})[side]) || {}).players || []) { const who = person(p.id, p.name, p.pos); who.side = who.side || side; }
    const stamp = row => Date.parse(row.observedAt) || 0;
    for (const row of detail.lines || []) {
      const stat = C.marketKey(row), who = row.athleteId && people.get(String(row.athleteId));
      if (!who || !who.side || row.alternate || !isNum(row.line) || !STATS.includes(stat)) continue;
      const kept = who.rows.get(stat), mine = own.find(p => String(p.athleteId) === who.id && (C.statKey(p) || C.marketKey(p)) === stat);
      const score = r => Number(Boolean(mine) && r.line === mine.line && bookLabel(r.book) === bookLabel(mine.book)) * 1e15 + stamp(r);
      if (!kept || score(row) > score(kept)) who.rows.set(stat, row);
    }
    /* What the books list beyond that, and the real price where my own check had held one back. */
    for (const row of detail.bookLines || []) {
      const stat = C.marketKey(row), who = people.get(String(row.athleteId)), kept = who && who.rows.get(stat);
      if (who && who.side && isNum(row.line) && STATS.includes(stat) && (!kept || kept.priceSuspect || !isNum(kept.odds))) who.rows.set(stat, row);
    }
    for (const row of pregame ? detail.alternateLines || [] : []) {
      const who = people.get(String(row.athleteId)), stat = C.marketKey(row);
      if (who && isNum(row.line) && isNum(row.odds) && row.odds >= -600 && STAT_WORD[stat] && C.quoteStatus({ ...row, state: 'open' }, g.kickoff, now).current) who.alts.push(row);
    }
    const valuesOf = (who, stat) => (recent[who.id] || {})[stat] || [];
    /* My number beside the book's main line (owner, Dec 18), never beside a play, an Out player or an unchecked bowl. */
    const projected = new Map(), numbersOk = !final && C.playerNumbersOk(g);
    for (const side of ['away', 'home']) { const block = (((detail.forecast || {}).players || {})[side]) || {}; for (const p of block.players || []) projected.set(String(p.id), { p, volume: block.volume }); }
    const modelOf = (who, stat, row, mine) => {
      const hit = numbersOk && !mine && own.every(p => String(p.athleteId) !== who.id || C.statKey(p)) && !row.alternate && !who.alts.includes(row) && !(who.ticket && (!who.ticket.stats || who.ticket.stats.includes(stat))) && !C.OUT_WORD.test(who.status || '') && projected.get(who.id);
      const value = hit && C.projMean(hit.p, { rec: 'receptions', car: 'carries' }[stat] || stat);
      return isNum(value) ? C.propModelHtml(value, row.line, STAT_WORD[stat] || stat, C.footballModelWhy(hit.p, hit.volume, stat)) : '';
    };
    const lineVM = (who, stat, row) => {
      const mine = own.find(p => String(p.athleteId) === who.id && (C.statKey(p) || C.marketKey(p)) === stat);
      const quoted = String(row.direction || 'over').toLowerCase() === 'under' ? 'under' : 'over', dir = mine && !row.alternate ? String(mine.direction).toLowerCase() : quoted;
      const pair = row.pair || {}, fresh = pregame && !row.priceSuspect && C.quoteStatus({ state: 'open', ...row }, g.kickoff, now).current;
      const price = x => !fresh ? null : isNum(pair[x]) ? pair[x] : quoted === x ? row.odds : null;
      return { line: row.line, word: STAT_WORD[stat] || stat, over: price('over'), under: price('under'), values: valuesOf(who, stat), model: modelOf(who, stat, row, mine),
        mine: mine && !row.alternate ? `${dir} ${mine.line} at ${oddsText(mine.odds)}` : '', href: C.playerLineHref({ league: g.league, athleteId: who.id, stat, line: row.line, direction: dir, book: bookLabel(row.book), gameId: g.id }) };
    };
    const propSide = side => {
      const other = g[side === 'away' ? 'home' : 'away'];
      const size = who => C.POS_GROUP[who.pos] === 'QB' ? 1000 : Math.max(0, ...['rushYds', 'recYds'].map(stat => who.rows.get(stat)?.line || 0));
      const ours = who => own.some(p => String(p.athleteId) === who.id) ? 2 : onTicket.has(who.id) ? 1 : 0;
      const listed = who => injured(side).find(row => String(row.id || '') === who.id || row.name === who.name);
      return { team: g[side], players: [...people.values()].filter(who => who.side === side && who.rows.size)
        .sort((a, b) => ours(b) - ours(a) || size(b) - size(a) || a.name.localeCompare(b.name))
        .map(who => {
          const stats = orderOf(who).filter(stat => who.rows.has(stat)), hurt = listed(who);
          who.status = hurt ? hurt.status : ''; who.ticket = onTicket.get(who.id) || null;
          return { id: who.id, name: who.name, pos: who.pos, status: hurt ? hurt.status : '', ours: ours(who) > 0, ticket: onTicket.get(who.id) || null, note: allowedWords(defRowsL, other, who.pos, stats[0]), lines: stats.map(stat => lineVM(who, stat, who.rows.get(stat))),
            alts: who.alts.sort((a, b) => String(a.stat).localeCompare(String(b.stat)) || a.line - b.line).map(row => lineVM(who, C.marketKey(row), row)) };
        }) };
    };
    const sides = ['away', 'home'].map(propSide), modelShown = sides.some(t => t.players.some(p => [...p.lines, ...(p.alts || [])].some(x => x.model))), checkedAt = [...(detail.lines || []), ...(detail.bookLines || [])].filter(r => C.quoteStatus({ state: 'open', ...r }, g.kickoff, now).current).map(r => r.observedAt).filter(Boolean).sort().pop();
    const propsHtml = sides.some(t => t.players.length) ? anchored('props', section('Player props', propTeams(g.league, sides), `<a class="more" href="#research/trends?game=${esc(g.id)}">Season trends ›</a>`,
      `${pregame ? `Each number is the book’s line. The bars are his last ten games, newest on the right, blue when he beat it.${checkedAt ? ` Prices checked ${esc(ago(checkedAt))}.` : ''}` : 'The lines from before kickoff, against his last five games. These are not live prices.'}${g.garbageTime ? ` <b>${GARBAGE}</b> Starters may sit early.` : ''}${modelShown ? ` ${C.MODEL_NOTE}` : ''}`)) : '';

    /* What each defense allows, by position. */
    const defRows = ((teams || {}).defense || {}).rows || {};
    const matchupSide = (offense, defense) => `<div class="card" style="min-width:0"><p class="eyebrow" style="margin-bottom:6px">${esc(offense.abbr)} offense vs ${esc(defense.abbr)} defense</p><div class="table-wrap"><table class="t"><thead><tr><th>Position</th><th class="n">Allowed a game</th><th class="n">Rank</th></tr></thead><tbody>${MATCHUP.map(([pos, key]) => {
      const r = C.rankOf(defRowsL, defense.id, pos, key);
      const tone = r ? C.rankTone(r.rank, r.of) : '';
      return `<tr><td>${esc(pos)} ${esc((C.LABEL[key] || key).toLowerCase())}</td><td class="n">${r ? esc(C.fixed(r.value)) : '–'}</td><td class="n">${r ? `<span class="rank ${tone}">${esc(r.rank)}/${esc(r.of)}</span>` : ''}</td></tr>`;
    }).join('')}</tbody></table></div></div>`;
    const matchupHtml = Object.keys(defRows).length ? section('Matchup: what each defense allows', `<div class="grid two">${matchupSide(g.away, g.home)}${matchupSide(g.home, g.away)}</div>`,
      `<a class="more" href="#research/players?view=defense&pl=${esc(g.league)}">All defenses →</a>`, 'This season, regular season only. Rank 1 allows the least. Green marks a defense that gives up a lot (soft), red one that gives up little (tough).') : '';

    /* Recent form. */
    const abbrOf = id => (((teams || {}).teams || {})[id] || {}).abbr || id;
    const form = side => {
      const rows = (((detail.teams || {})[side]) || {}).form || [];
      if (!rows.length) return `<p class="muted small">${esc(g[side].abbr)}: no stored games yet.</p>`;
      return `<div class="card"><p class="inj-h">${esc(g[side].name)}</p>${rows.map(r => {
        const word = r.pf > r.pa ? 'W' : r.pf < r.pa ? 'L' : 'T', day = String(r.date).split('-');
        return `<${r.gameId ? `a href="#game/${esc(r.gameId)}"` : 'div'} class="fm"><span>${esc(`${Number(day[1])}/${Number(day[2])}`)} ${r.home === false ? 'at' : 'vs'} ${esc(abbrOf(r.opp))}</span><b class="${word === 'W' ? 'green' : word === 'L' ? 'red' : ''}">${word} ${esc(r.pf)}–${esc(r.pa)}</b><small>${isNum(r.yards) && isNum(r.yardsAllowed) ? `${esc(r.yards)} yards, gave up ${esc(r.yardsAllowed)}` : ''}</small></${r.gameId ? 'a' : 'div'}>`;
      }).join('')}</div>`;
    };

    /* Injuries. */
    const injBlock = side => {
      const list = (((detail.teams || {})[side]) || {}).injuries || [];
      if (!list.length) return `<p class="small muted">${esc(g[side].abbr)}: nobody listed.</p>`;
      return `<div class="card"><p class="eyebrow">${esc(g[side].name)}</p>${injuryList(list)}</div>`;
    };
    const injuryHtml = g.league === 'NFL' ? section('Injury report', `<div class="grid two">${injBlock('away')}${injBlock('home')}</div>`, '', 'Starters are first on ESPN’s depth chart.')
      : section('Injuries', '<p class="small muted">College injury reports are not covered by the feed. Check team sources before relying on a projection.</p>');

    const tdw = pregame && now < Date.parse(g.kickoff) ? (detail.scorerResearch || []).filter(row => {
      const roleAge = now - Date.parse(row.roleSnapshotAt);
      const availabilityAge = now - Date.parse(row.availabilityCheckedAt);
      return roleAge >= 0 && roleAge <= 7 * 86400000 && availabilityAge >= 0 &&
        availabilityAge <= 4 * 3600000 && row.games >= 3;
    }).slice(0, 5) : [];
    const tdAt = tdw.map(r => r.roleSnapshotAt).sort().pop();
    const touchdownSide = side => {
      const rows = tdw.filter(r => r.side === side);
      return `<div class="card"><h3>${esc(g[side].name)}</h3>${rows.length ? rows.map(r =>
        `<p class="small"><a href="#player/${esc(g.league)}/${esc(r.athleteId)}"><b>${esc(r.player)}</b></a><br>
        ${esc(r.redZone)} red-zone carries + targets · ${esc(r.inside10)} inside the 10<br>
        ${esc(r.touchdowns)} TDs in ${esc(r.games)} games · ${esc(r.priceStatus || 'No verified TD price')}</p>`
      ).join('') : '<p class="small muted">No verified opportunity rows.</p>'}</div>`;
    };
    const tdHtml = tdw.length ? section('Touchdown opportunities', `<div class="grid two">${touchdownSide('away')}${touchdownSide('home')}</div>`, '',
      `Scoring opportunity research. Role data as of ${esc(ago(tdAt))}.`) : '';
    /* Everything from my own formula, in one closed fold. It has not beaten the closing line, so no play comes from it. */
    const inGame = !pregame && !final && !g.statusWord && isNum(model.home) && isNum(model.away);
    const numbers = inGame ? whySection(g, why, final) : `<section class="section"><details class="more-box kt-numbers" data-box="numbers:${esc(g.id)}" id="model-vs"><summary>My projected score</summary>
      <p class="small muted" style="margin:4px 0 12px">I keep this in public and grade it, but I don’t pick plays off it. The book’s closing line has been as good or better.</p>
      ${finalModel || modelBlock}${modelRecord(g.league, { today }, { byTime: 'game', voice: 'my' })}${whySection(g, why, final)}</details></section>`;
    const liveProjection = inGame ? section('Pregame projection',
      modelBlock, '', `Full-game forecast${model.publishedAt ? ` saved ${esc(ctx.whenShort(model.publishedAt))}` : ' from before kickoff'}.`) : '';
    const noPlay = pregame ? '<p class="gp-none">No play from me in this game yet. If I find one, it shows up here and in Discord.</p>' : '';

    return `${back}${head(g.league === 'CFB' ? 'College football' : 'NFL', title, '')}${header}${liveStamp(liveNow.refreshed)}${liveProjection}${gamePlays(g, picks) || noPlay}${finalHtml}
      ${propsHtml}${depthHtml}${injuryHtml}${matchupHtml}
      ${section('Recent form', `<div class="grid two">${form('away')}${form('home')}</div>`)}
      ${tdHtml}${firstQuarterStats(detail.firstQuarterPlayers, teams)}${contractBonuses(g, detail.contractBonuses)}${numbers}${actions}`;
  };
  return { game };
});
