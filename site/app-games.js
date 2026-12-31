'use strict';
/* Lazily loaded Games pages: the slate (with the college navigator), live scores, finals, the game page and the team page.
   app.js supplies the shared, already-tested view helpers; this bundle stays out of the first-load shell. */
(function (root, factory) {
  root.KRGames = factory;
})(typeof globalThis !== 'undefined' ? globalThis : this, function (ctx) {
  const { C, L, state, esc, head, section, empty, seg, segLinks, FOOTBALL, LEAGUE_NAME, teamDirectory,
    maybe, get, indexGames, withLive, defenseRows, projCard, teamMark, headshot, whenShort, dayLabel,
    bookLabel, ago, oddsText, isNum, inLeague, setLeague, liveStamp, liveFor, LIVE, favSpread, quoteAge,
    etDay, lineData, niceTitle, favoritePath, pctText, modelRecord, allPicks, gameRow, clock, gamePlays, playCards, lastTen, propTeams, ticketPlayers, setPlayExtras } = ctx;
  const views = {};
  /* Navigator, "why" and badge styles arrive with this bundle, so the first-load shell stays inside its budget. */
  const GAMES_CSS = ".kt-worth-strip { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(196px, 1fr); gap: 10px; margin: 10px 0 6px; padding-bottom: 6px; }\n.kt-worth-card { display: grid; gap: 4px; align-content: start; padding: 10px 12px; background: var(--felt); border: 1px solid var(--line); border-radius: var(--radius); color: var(--chalk); min-width: 0; }\n.kt-worth-card:hover { text-decoration: none; border-color: var(--line-strong); }\n.kt-worth-card .wc-t { font: 700 15px/1.1 var(--font-display); letter-spacing: .03em; text-transform: uppercase; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }\n.kt-worth-card b { font: 500 14px/1.3 var(--font-body); color: var(--kookd); }\n.kt-worth-card small { font-size: 13px; color: var(--dim); }\n"
    + ".nav-bar { display: flex; flex-wrap: wrap; gap: 8px 10px; align-items: center; margin: 0 0 12px; }\n.nav-bar .select { min-height: 38px; padding: 6px 10px; }\n"
    + ".today-game-list { display:grid; gap:8px; margin-top:10px; }\n.today-game-row { display:grid; grid-template-columns:minmax(0,1fr) auto 14px; align-items:center; gap:10px; padding:10px 12px; border:1px solid var(--line); border-radius:13px; background:var(--felt); color:var(--chalk); }\n.today-game-row:hover { border-color:var(--line-strong); text-decoration:none; }\n.today-game-row.is-live { border-color:rgba(94, 155, 214,.55); }\n.today-game-matchup { display:grid; gap:6px; min-width:0; }\n.today-game-team { display:flex; align-items:center; gap:9px; min-width:0; }\n.today-game-team b { overflow:hidden; font:600 16px/1.2 var(--font-body); text-overflow:ellipsis; white-space:nowrap; }\n.today-game-team .tm { width:26px; height:26px; }\n.today-game-read { display:grid; justify-items:end; gap:4px; text-align:right; }\n.today-game-read small { color:var(--dim); font-size:14px; line-height:1.2; }\n.today-game-read b { font:700 20px/1 var(--font-display); }\n.today-game-read > span { color:var(--dim); font-size:14px; line-height:1.2; }\n.today-game-arrow { color:var(--kookd); font-size:22px; }\n"
    + `.cbb-slate { list-style:none; padding:0; margin:12px 0; border:1px solid var(--line); border-radius:var(--radius); background:var(--felt); }
      .cbb-slate li + li { border-top:1px solid var(--line); }
      .cbb-slate-row { display:grid; grid-template-columns:minmax(0,1.75fr) minmax(0,1fr) minmax(0,1.3fr) minmax(0,.85fr);
        gap:12px; align-items:start; padding:12px 14px; color:var(--chalk); font-variant-numeric:tabular-nums; }
      .cbb-slate-row:hover { background:var(--felt-high); text-decoration:none; }
      .cbb-slate-row:hover .cbb-slate-matchup b { text-decoration:underline; }
      .cbb-slate-row:focus-visible { outline-offset:-3px; }
      .cbb-slate-row span { display:grid; gap:3px; min-width:0; overflow-wrap:anywhere; }
      .cbb-slate-row small { font-size:12px; line-height:1.25; color:var(--dim); }
      .cbb-slate-row b { font-size:14px; line-height:1.25; }
      @media (max-width:600px) {
        .cbb-slate-row { grid-template-columns:minmax(0,1fr) minmax(0,1.25fr) minmax(0,.8fr); gap:8px; padding:11px; }
        .cbb-slate-matchup { grid-column:1/-1; }
      }
      .slate-favorites { list-style:none; padding:0; margin:10px 0 0; border:1px solid var(--line); border-radius:var(--radius); background:var(--felt); }
      .slate-favorites li + li { border-top:1px solid var(--line); }
      .slate-favorite-row { display:grid; grid-template-columns:3ch minmax(0,1.45fr) minmax(0,1.1fr) minmax(0,.8fr); gap:10px; padding:12px; align-items:start; }
      .slate-favorite-row > span:not(.slate-rank) { display:grid; gap:3px; min-width:0; overflow-wrap:anywhere; }
      .slate-favorite-row small, .slate-rank { font-size:12px; color:var(--dim); }
      .slate-favorite-row .slate-prop { grid-column:2 / -1; border-top:1px solid var(--line); padding-top:6px; }
      .slate-favorite-row .slate-posted { color:var(--kookd); }
      .slate-day { display:flex; flex-wrap:wrap; align-items:center; gap:8px; margin:12px 0; }
      .slate-day input { max-width:100%; }
      @media (max-width:600px) {
        .slate-favorite-row { grid-template-columns:3ch minmax(0,1fr) minmax(0,.85fr); gap:6px 8px; }
        .slate-rank { grid-row:1/3; }
        .slate-matchup { grid-column:2/-1; }
        .slate-price { text-align:right; }
      }
    `;
  if (typeof document !== 'undefined' && document.head && document.createElement && !(document.getElementById && document.getElementById('kr-games-css'))) {
    const style = document.createElement('style'); style.id = 'kr-games-css'; style.textContent = GAMES_CSS; document.head.appendChild(style);
  }
  /* ---------- game cards for finals and the team page ---------- */
  const navCard = (g, opts = {}) => {
    if (g.cbbSource || g.nbaSource) return bballCard(g.cbbSource || g.nbaSource);
    const market = g.market || {}, priceAge = market.retrievedAt ? quoteAge(market.retrievedAt, g.kickoff, Date.now(), { odds: -110, state: 'open' }) : null;
    const fresh = priceAge && ['fresh', 'aging'].includes(priceAge.kind);
    return projCard(g, { ...opts, extra: market.retrievedAt && fresh ? `<p class="small muted">${esc(bookLabel(market.book) || 'Book')} · checked ${esc(ago(market.retrievedAt))}</p>` : '' });
  };
  const gameTabs = tab => `<div class="chip-scroll">${segLinks([['#games', ['ALL', 'NFL', 'CFB', 'NBA', 'CBB'].includes(state.league) ? 'Board' : 'Upcoming', 'upcoming'], ['#games/favorites', 'Favorite lines', 'favorites'], ['#games/live', 'Live & scores', 'live'], ['#games/final', 'Finals', 'final'], ['#first-quarter', '1Q Player Stats', 'first-quarter']], tab)}</div>`;
  const teamSearch = () => `<div class="grow"><label class="sr" for="gq">Find a team</label><input id="gq" class="search" type="search" placeholder="Find a team" value="${esc(state.games.q || '')}" data-input="gq" autocomplete="off" maxlength="80"></div>`;
  const projectionWindow = (rows, newest = false) => {
    const q=String(state.games.q || '').trim().toLowerCase();
    const matches=rows.filter(g=>!q || ['home','away'].some(side=>Object.values(g.teams[side] || {}).some(v=>String(v).toLowerCase().includes(q))));
    const days=[...new Set(matches.map(g=>C.dayOf(g.kickoff)))].sort();
    const day=state.games.upDay==='all' || days.includes(state.games.upDay) ? state.games.upDay : newest ? days[days.length-1] : days[0];
    const labels=days.map(d=>[d,`${dayLabel(matches.find(g=>C.dayOf(g.kickoff)===d).kickoff)} · ${matches.filter(g=>C.dayOf(g.kickoff)===d).length}`]);
    return {rows:q || day==='all' ? matches : matches.filter(g=>C.dayOf(g.kickoff)===day),html:`<div class="toolbar">${days.length>1 ? `<div class="chip-scroll">${seg('gup',[...labels,['all',`All · ${matches.length}`]],day)}</div>`:''}${teamSearch()}</div>`};
  };
  const freshCbbSpread = (game, now = Date.now()) => {
    const age = now - Date.parse(game.spreadQuote?.observedAt);
    return age >= 0 && age <= 14400000 && Date.parse(game.kickoff) > now ? game.spreadQuote : null;
  };
  /* ---------- basketball (owner, Dec 3): the same card, props and folds as football ---------- */
  const bballTeam = (g, side) => { const t = g.teams[side]; return { ...t, name: t.shortName || t.name || t.displayName || t.abbreviation, abbr: t.abbreviation || t.shortName || t.name, score: g.scores?.[side] ?? t.score ?? null }; };
  /* The book's own board, only while the prices are under four hours old and the game has not tipped. */
  const bballMarket = g => {
    const now = Date.now(), at = q => Date.parse(q?.retrievedAt || q?.observedAt), waiting = (!g.status || g.status === 'scheduled') && Date.parse(g.kickoff) > now;
    const [s, t, m] = [g.spreadQuote, g.totalQuote, g.moneylineQuote].map(q => q && waiting && now - at(q) >= 0 && now - at(q) <= 14400000 ? q : null);
    const seen = [s, t, m].filter(Boolean);
    return seen.length ? { spread: s?.homeLine, spreadOdds: s?.home ?? s?.homeOdds, awaySpreadOdds: s?.away ?? s?.awayOdds, total: t?.line, overOdds: t?.over, underOdds: t?.under,
      homeML: m?.home, awayML: m?.away, book: seen[0].book, retrievedAt: seen.map(q => q.retrievedAt || q.observedAt).sort()[0] } : null;
  };
  const bballCard = (g, opts = {}) => {
    const live = ['in_progress', 'delayed', 'suspended'].includes(g.status), final = g.status === 'final', off = ['postponed', 'cancelled', 'canceled'].includes(g.status);
    const market = bballMarket(g), started = !live && !final && !off && Date.parse(g.kickoff) <= Date.now();
    return projCard({ id: g.id, league: g.id.slice(0, 3), kickoff: g.kickoff, neutral: g.projection?.neutral, home: bballTeam(g, 'home'), away: bballTeam(g, 'away'), state: live ? 'in' : 'pre', completed: final,
      status: live ? g.statusDetail || LIVE_WORD[g.status] : '', statusWord: off ? LIVE_WORD[g.status] : '', market }, { ...opts, noLine: started ? 'Tip time has passed. The score shows here once it updates.' : 'No book line yet.',
      extra: market ? `<p class="small muted">${esc(bookLabel(market.book))} · checked ${esc(ago(market.retrievedAt))}</p>` : '' });
  };
  const cbbSlateRow = g => {
    const home = bballTeam(g, 'home'), away = bballTeam(g, 'away'), m = bballMarket(g) || {};
    return gameRow({ href: `#game/${g.id}`, away, home, league: 'CBB', status: whenShort(g.kickoff), line: isNum(m.spread) ? favSpread(home.abbr, away.abbr, m.spread) : '', total: isNum(m.total) ? C.fixed(m.total, 1) : '' });
  };
  const BBALL = { pts: 'points', reb: 'rebounds', ast: 'assists', fg3m: 'threes', pra: 'points + rebounds + assists', pr: 'points + rebounds', pa: 'points + assists', ra: 'rebounds + assists' };
  const BBALL_PARTS = { pra: ['pts', 'reb', 'ast'], pr: ['pts', 'reb'], pa: ['pts', 'ast'], ra: ['reb', 'ast'] };
  const basketballStat = row => row.stat || ({ points: 'pts', rebounds: 'reb', assists: 'ast', threes: 'fg3m' }[String(row.statName || '').toLowerCase()]);
  const isBasketballTeam = (row, team) => {
    if (row.team && team.id) return String(row.team) === String(team.id);
    return (row.teamAbbr && team.abbreviation && row.teamAbbr.toLowerCase() === team.abbreviation.toLowerCase())
      || [team.name, team.shortName, team.displayName].filter(Boolean).some(name => name.toLowerCase() === String(row.teamName || '').toLowerCase());
  };
  /* Only a real listing is a badge: our own unfinished checks are not a player's status. */
  const bballStatus = rows => {
    const word = rows.map(row => /^Availability:\s*(.+)/i.exec(row.hold || '')?.[1]?.trim()).find(Boolean);
    return word && !/^(available|active)$/i.test(word) ? word : '';
  };
  const basketballProps = (league, game, detail, props, picks) => {
    const event = String(game.id).slice(4), rows = (props?.rows || []).filter(row => String(row.eventId) === event), recent = detail.recentValues || {};
    const now = Date.now(), pregame = (!game.status || game.status === 'scheduled') && Date.parse(game.kickoff) > now;
    const fresh = row => pregame && now - Date.parse(row.sourceAt) >= 0 && now - Date.parse(row.sourceAt) <= 14400000;
    const mine = picks.filter(p => p.gameId === game.id && p.status !== 'withdrawn' && !p.result && p.athleteId);
    /* One quote a stat: the line and book we posted, then DraftKings, then whoever has it. */
    const rank = row => Number(mine.some(p => String(p.athleteId) === String(row.athleteId) && C.statKey(p) === basketballStat(row) && p.line === row.line && bookLabel(p.book) === bookLabel(row.book))) * 2 + Number(bookLabel(row.book) === 'DraftKings');
    const valuesOf = (id, stat) => {
      const r = recent[id] || {}, parts = BBALL_PARTS[stat];
      return (parts ? r[parts[0]] ? r[parts[0]].map((v, i) => parts.reduce((sum, key) => sum + r[key][i], 0)) : [] : r[stat]) || [];
    };
    const onTicket = ticketPlayers(game.id, picks);
    const average = values => values.length ? values.reduce((sum, v) => sum + v, 0) / values.length : null;
    const minutesOf = id => average(((recent[id] || {}).min || []).slice(-5));
    const teams = ['away', 'home'].map(side => {
      const players = new Map();
      for (const row of rows) {
        const stat = basketballStat(row);
        if (!BBALL[stat] || !row.athleteId || !isNum(row.line) || !isBasketballTeam(row, game.teams[side])) continue;
        const id = String(row.athleteId), who = players.get(id) || { id, name: row.name, stats: new Map(), rows: [] }, had = who.stats.get(stat);
        who.rows.push(row);
        if (!had || rank(row) > rank(had)) who.stats.set(stat, row);
        players.set(id, who);
      }
      const entries = new Map((detail.players || []).map(entry => [String(entry[0]), entry]));
      const outNames = new Set(((game.out || {})[game.teams[side].id] || []).filter(p => C.OUT_WORD.test(p.status || '')).map(p => p.name));
      return { team: bballTeam(game, side), players: [...players.values()].map(who => {
        const minutes = minutesOf(who.id), own = mine.filter(p => String(p.athleteId) === who.id), ticket = onTicket.get(who.id);
        /* My number (owner, Dec 18): never beside a play or ticket leg, an Out player, or after the final. */
        const numbers = game.status !== 'final' && !outNames.has(who.name) && !C.OUT_WORD.test(bballStatus(who.rows)) && own.every(p => C.statKey(p));
        const modelOf = (row, stat, play) => numbers && !play && !(ticket && (!ticket.stats || ticket.stats.includes(stat))) && row.projection && !row.hold
          ? C.propModelHtml(row.projection.value, row.line, BBALL[stat], C.nbaModelWhy(row.projection, BBALL[stat])) : '';
        return { id: who.id, name: who.name, pos: entries.get(who.id)?.[2] || '', sub: minutes != null ? `${Math.round(minutes)} minutes a game lately` : '', status: bballStatus(who.rows), own: own.length, ours: own.length > 0 || onTicket.has(who.id), ticket: onTicket.get(who.id) || null, weight: who.stats.get('pts')?.line || 0,
          lines: Object.keys(BBALL).filter(stat => who.stats.has(stat)).map(stat => {
            const row = who.stats.get(stat), play = own.find(p => C.statKey(p) === stat);
            return { line: row.line, word: BBALL[stat], over: fresh(row) ? row.over : null, under: fresh(row) ? row.under : null, values: valuesOf(who.id, stat), model: modelOf(row, stat, play), mine: play ? `${play.direction} ${play.line} at ${oddsText(play.odds)}` : '',
              href: C.playerLineHref({ league, athleteId: who.id, stat, line: row.line, direction: play?.direction || 'over', book: bookLabel(row.book), gameId: game.id }) };
          }) };
      }).sort((a, b) => b.own - a.own || Number(b.ours) - Number(a.ours) || b.weight - a.weight || a.name.localeCompare(b.name)) };
    });
    if (teams.some(t => t.players.length)) {
      const checked = rows.filter(fresh).map(row => row.sourceAt).filter(Boolean).sort().pop();
      const note = teams.some(t => t.players.some(p => p.lines.some(x => x.model))) ? ` ${C.MODEL_NOTE}` : '';
      return section('Player props', propTeams(league, teams, 5), '', `${pregame ? `Each number is the book’s line. The bars are his last ten games, newest on the right, blue when he beat it.${checked ? ` Prices checked ${esc(ago(checked))}.` : ''}` : 'The lines from before tip, against his last five games. These are not live prices.'}${note}`);
    }
    /* No book prices (most college games): who plays, and what they have done in their last five. */
    const table = side => {
      const team = game.teams[side], list = (detail.players || []).filter(entry => String(entry[3]) === String(team.id) && recent[entry[0]]?.pts?.length).map(entry => ({ entry, r: recent[entry[0]], minutes: minutesOf(entry[0]) }))
        .filter(row => row.minutes >= 10).sort((a, b) => b.minutes - a.minutes).slice(0, 9), t = bballTeam(game, side);
      return list.length ? `<div class="card"><p class="eyebrow">${esc(t.name)}</p><div class="table-wrap"><table class="t"><thead><tr><th>Player</th><th class="n">Min</th><th class="n">Pts</th><th class="n">Reb</th><th class="n">Ast</th></tr></thead><tbody>${list.map(({ entry, r, minutes }) =>
        `<tr><td><a href="#player/${league}/${esc(entry[0])}">${esc(entry[1])}</a></td><td class="n">${Math.round(minutes)}</td>${['pts', 'reb', 'ast'].map(key => `<td class="n">${C.fixed(average(r[key].slice(-5)), 1)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></div>` : '';
    };
    const tables = table('away') + table('home');
    return tables ? section('Who plays', `<div class="grid two">${tables}</div>`, '', 'Averages over each player’s last five games.') : '';
  };
  const bballOut = game => {
    const card = side => { const list = (game.out || {})[game.teams[side].id] || []; return list.length ? `<div class="card"><p class="eyebrow">${esc(bballTeam(game, side).name)}</p>${list.map(p => `<p class="inj"><span class="badge warn">${esc(p.status)}</span><b>${esc(p.name)}</b> <span class="muted">${isNum(p.minutes) ? `${esc(Math.round(p.minutes))} minutes a game${p.lastSeason ? ' last season' : ''}` : ''}</span></p>`).join('')}</div>` : ''; };
    const cards = card('away') + card('home');
    return cards ? section('Who’s out', `<div class="grid two">${cards}</div>`, '', 'Rotation players only. Check the report again before tip.') : '';
  };
  /* Who has done more, or less, with a listed-out teammate missing this season (scripts/best_lines.py). */
  const bballWithout = (game, without) => {
    const cards = ['away', 'home'].flatMap(side => ((without || {})[game.teams[side].id] || []).map(group => {
      const top = Math.max(...group.players.flatMap(p => [p.with, p.without]), 1), bar = (v, on) => `<span class="wo-bar${on ? ' on' : ''}" style="width:${Math.max(4, Math.round(100 * v / top))}%"></span>`;
      return `<div class="card"><p class="eyebrow">${esc(bballTeam(game, side).abbr)} without ${esc(group.name)}</p>${group.players.map(p => `<a class="wo" href="#player/NBA/${esc(p.id)}"><b>${esc(p.name)}</b><small>${esc(p.games)} games without · ${esc(p.minWithout)} min</small>
        <span class="wo-row">${bar(p.with)}<i class="num">${esc(p.with)} with</i></span><span class="wo-row">${bar(p.without, true)}<i class="num">${esc(p.without)} without</i></span></a>`).join('')}</div>`; }));
    return cards.length ? section('With and without', `<div class="grid two">${cards.join('')}</div>`, '', 'Points a game this season, with him in the lineup and with him out.') : '';
  };
  const bballTeams = game => {
    const card = side => { const s = game.stats?.[side]?.current; return s?.games ? `<div class="card"><p class="eyebrow">${esc(bballTeam(game, side).name)}</p><p><b>${esc(s.wins)}–${esc(s.losses)}</b> · scores ${esc(s.ppg)}, gives up ${esc(s.allowed)} a game</p></div>` : ''; };
    const cards = card('away') + card('home');
    return cards ? section('This season', `<div class="grid two">${cards}</div>`) : '';
  };
  const bballPregameProjection = (game, generatedAt) => {
    const p = game.projection, tip = Date.parse(game.kickoff), at = Date.parse(game.projectedAt || generatedAt);
    if (!isNum(p?.home) || !isNum(p?.away) || game.hold || ['postponed', 'canceled', 'cancelled'].includes(game.status)) return null;
    if ((!game.status || game.status === 'scheduled') && Date.now() < tip) return p;
    return at < tip && at <= Date.now() ? p : null;
  };
  const bballNumbers = (game, p, generatedAt) => {
    if (!p) return '';
    const home = bballTeam(game, 'home').abbr, away = bballTeam(game, 'away').abbr, m = bballMarket(game) || {};
    const started = Date.now() >= Date.parse(game.kickoff) || (game.status && game.status !== 'scheduled');
    const at = game.projectedAt || generatedAt;
    const chance = chanceOf(p.winProb);
    if (started) {
      const margin = C.modelSpread(home, away, marginOf(p));
      return section('Pregame projection', `<div class="card"><p><b>${esc(away)} ${esc(C.fixed(p.away, 0))}, ${esc(home)} ${esc(C.fixed(p.home, 0))}</b></p>
        <p>Spread · ${esc(margin)}${isNum(p.total) ? ` · Total ${esc(C.fixed(p.total, 1))}` : ''}</p>
        ${chance != null ? `<p>Win chance · ${esc(chance >= .5 ? home : away)} ${shown(Math.max(chance, 1 - chance))}%</p>` : ''}
        <p class="small muted">Full-game forecast saved ${esc(whenShort(at))}.</p></div>`);
    }
    const row = (label, mine, book) => `<tr><td>${label}</td><td class="n">${esc(mine)}</td><td class="n">${esc(book || '–')}</td></tr>`;
    return `<section class="section"><details class="more-box" data-box="numbers:${esc(game.id)}" id="model-vs"><summary>My projected score</summary>
      <p class="small muted" style="margin:4px 0 12px">I keep this in public and grade it, but I don’t pick plays off it. It does not know who is out tonight.</p>
      <div class="table-wrap"><table class="t"><thead><tr><th></th><th class="n">Mine</th><th class="n">Book</th></tr></thead><tbody>${row('Score', `${away} ${C.fixed(p.away, 0)}, ${home} ${C.fixed(p.home, 0)}`)}${row('Spread', C.modelSpread(home, away, isNum(p.margin) ? p.margin : p.home - p.away), isNum(m.spread) ? C.modelSpread(home, away, -m.spread) : '')}${isNum(p.total) ? row('Total', C.fixed(p.total, 1), isNum(m.total) ? C.fixed(m.total, 1) : '') : ''}</tbody></table></div>${p.sparse ? '' : C.teamLeanHtml(home, away, marginOf(p), m.spread, p.total, m.total)}</details></section>`;
  };
  views.cbbPicks = (data, onlyToday = false) => {
    const r = data.picks || {}, all = r.plays || [];
    const plays = all.filter(p => !onlyToday || C.dayOf(p.kickoff) === etDay());
    if (!plays.length && onlyToday) return '';
    return `<section class="section" id="cbb-picks"><h2>CBB picks</h2><p>${esc(r.win || 0)}–${esc(r.loss || 0)} · ${esc(Number(r.units || 0).toFixed(2))}u</p><p class="small muted">${esc(r.note || 'Sourced desk picks, separate from model research and fun tickets.')}</p><div class="projs">${plays.map(p => {
      const t = p.game.teams, pick = p.marketType === 'total' ? `${p.direction.toUpperCase()} ${p.line}` : `${t[p.direction].abbreviation} ${p.line > 0 ? '+' : ''}${p.line}`;
      return `<article class="card" id="${esc(p.id)}"><p class="eyebrow">CBB PICK · 1u</p><h3>${esc(t.away.name)} at ${esc(t.home.name)}</h3><h2>${esc(pick)}</h2><p>${esc(p.odds > 0 ? '+' + p.odds : p.odds)} · ${esc(p.book)}</p><p>${esc(p.reason)}</p><details><summary>What could beat it</summary><p>${esc(p.countercase)}</p></details><p class="small">${esc(p.result ? p.result.toUpperCase() + ' · ' + (p.marketType === 'total' ? 'Game total: ' : t[p.direction].abbreviation + ' scoring margin: ') + p.actual : 'Open')} · Posted ${esc(whenShort(p.publishedAt))}</p><a href="data/cards/${esc(p.id.toLowerCase())}.png" target="_blank" rel="noopener">Original card ›</a></article>`;
    }).join('')}</div>${plays.length ? '' : '<p>No CBB straight posted yet.</p>'}<a href="#record?sport=CBB">Every CBB pick ›</a></section>`;
  };
  views.cbbToday = async (opts = {}) => {
    let data;
    try { data = await get('app/cbb.json'); }
    catch (_) { return head('College basketball', 'College basketball games', '') + (opts.gamesPage ? gameTabs('upcoming') : '') + '<p>CBB research could not be loaded. Please try again.</p>'; }
    const available=(data.games || []).filter(g=>g.kickoff && Date.parse(g.kickoff)>Date.now());
    const window=projectionWindow(available),rows=window.rows,projected=rows.filter(g=>g.projection);
    const groups = new Map();
    for (const s of data.sheets || []) if (rows.some(g => g.date === s.date)) {
      if (!groups.has(s.date)) groups.set(s.date, []);
      groups.get(s.date).push(s);
    }
    const sheets = [...groups].map(([day, list], i) => `<details><summary>${esc(day)} · ${esc(list.length)} sheets</summary><div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin:10px 0">${list.map(s => `<a class="btn" style="white-space:normal" href="data/app/${esc(s.file)}?v=${esc(encodeURIComponent(data.generatedAt || data.checkedAt || 'current'))}" target="_blank" rel="noopener">Sheet ${esc(s.page)}/${esc(s.pages)}</a>`).join('')}</div></details>`).join('');
    const availableCount = rows.filter(game => freshCbbSpread(game)).length;
    const browsing = Boolean(String(state.games.q || '').trim());
    const shown = opts.preview && !browsing ? rows.slice(0, 6) : rows;
    const slateLabel = shown.length < rows.length ? `View all ${rows.length} matchups` : 'Full college hoops slate';
    const tools = opts.preview ? `<div class="btn-row"><a class="btn small" href="#games/upcoming?sport=CBB">${slateLabel}</a><a class="btn small" href="#edges?sport=CBB&amp;type=games">Compare spreads</a><a class="btn small" href="#research/players?sport=CBB">Player charts</a></div>` : '';
    return head('College basketball', 'College basketball games', `${rows.length} game${rows.length === 1 ? '' : 's'} · ${projected.length} projected · ${availableCount} with a fresh spread`)
      + `${opts.gamesPage ? gameTabs('upcoming') : views.cbbPicks(data, true)}
        ${tools}
        ${!data.scheduleFresh ? '<p>Schedule update needed. Projections are held.</p>' : ''}
        ${window.html}
        ${rows.length ? `<div class="today-game-list">${shown.map(cbbSlateRow).join('')}</div>` : '<p>No upcoming games match this view.</p>'}
        ${sheets ? `<details class="more-box"><summary>Projection sheets</summary>${sheets}</details>` : ''}
        ${data.note ? `<details class="more-box"><summary>About these projections</summary><p class="small muted">${esc(data.note)}</p></details>` : ''}
        <p><a href="#games/live?sport=CBB">Live scores & finals ›</a> · <a href="#record?sport=CBB">CBB Results ›</a></p>`;
  };

  const RANKED_LEAGUES = ['NFL', 'NBA', 'CFB', 'CBB'];
  /* The four sports with lines and a model; scores-only sports have nothing to compare here. */
  const FAVORITE_LEAGUES = RANKED_LEAGUES;
  const boardPrice = (quote, kickoff, now) => Boolean(bookLabel(quote.book) && isNum(quote.odds) && Math.abs(quote.odds) >= 100
    && Date.parse(quote.observedAt) <= now
    && ['fresh', 'aging'].includes(quoteAge(quote.observedAt, kickoff, now, quote).kind));
  /* Reader wording for a team-level availability hold; the internal freshness limit stays private (owner, Oct 7). */
  const nbaLineupsPending = game => !game.rosterContext?.reportedAt || Boolean(game.rosterContext.holds?.length);
  const footballFavorites = rows => rows.filter(row => {
    const grade = row.grade || {};
    const liked = row.athleteId ? grade.view === 'lean' : grade.pricePaired && ['lean', 'strong'].includes(grade.tier);
    return liked && grade.calibrated && !grade.thin && !grade.limited && !grade.unproven
      && !row.roleHold && !row.priceHold && !row.injuryHold && isNum(grade.edge) && grade.edge > 0;
  }).map(row => ({ ...row, score: row.grade.edge, status: 'Research lean' }));

  const basketballFavorites = (game, league, now) => {
    const projection = game.projection;
    if (!projection || projection.sparse || game.hold) return [];
    const status = league === 'CBB' ? 'Team-rating lean' : 'Research lean';
    const candidates = [];
    const spread = game.spreadQuote;
    if (isNum(projection.margin) && isNum(spread?.homeLine) && spread.awayLine === -spread.homeLine
        && [spread.homeOdds ?? spread.home, spread.awayOdds ?? spread.away].every(odds => isNum(odds) && Math.abs(odds) >= 100)) {
      const gap = projection.margin + spread.homeLine;
      const side = gap > 0 ? 'home' : 'away';
      const team = game.teams[side];
      candidates.push({ title: C.spreadText(team.shortName || team.name || team.abbreviation, spread[side + 'Line']),
        odds: spread[side + 'Odds'] ?? spread[side], book: spread.book, observedAt: spread.observedAt || spread.retrievedAt, score: Math.abs(gap), status });
    }
    const total = league === 'NBA' && game.totalQuote;
    if (isNum(projection.total) && isNum(total?.line)
        && [total.over, total.under].every(odds => isNum(odds) && Math.abs(odds) >= 100)) {
      const gap = projection.total - total.line;
      candidates.push({ title: `${gap > 0 ? 'Over' : 'Under'} ${total.line}`, odds: gap > 0 ? total.over : total.under,
        book: total.book, observedAt: total.retrievedAt, score: Math.abs(gap), status });
    }
    return candidates.filter(row => row.score >= .05 && boardPrice(row, game.kickoff, now));
  };

  const favoriteProp = (game, league, prices, nbaProps, line, now) => {
    const kickoff = Date.parse(game.kickoff);
    if (!(kickoff > now) || game.completed || ['in', 'post'].includes(game.state)
        || /postpon|cancel|final/i.test(game.status || '')) return null;
    const eligible = row => row.athleteId && row.title && Date.parse(row.kickoff) === kickoff
      && String(row.athleteId) !== String(line.athleteId) && boardPrice(row, game.kickoff, now);
    if (FOOTBALL.includes(league)) {
      const props = prices.filter(row => row.state === 'open' && row.freshness !== 'stale' && eligible(row));
      return footballFavorites(props).sort((a, b) => b.score - a.score || b.odds - a.odds || a.title.localeCompare(b.title))[0];
    }
    if (league !== 'NBA' || game.status !== 'scheduled' || nbaLineupsPending(game)) return null;
    return nbaProps.map(row => ({
      ...row, title: `${row.name} ${row.side} ${row.line} ${row.statName}`, observedAt: row.sourceAt, odds: row[row.side],
    })).find(row => row.name && row.statName && ['over', 'under'].includes(row.side) && isNum(row.line)
      && [row.over, row.under].every(odds => isNum(odds) && Math.abs(odds) >= 100)
      && Date.parse(row.availabilityReportedAt) <= now && now - Date.parse(row.availabilityReportedAt) <= 3600000
      && eligible(row));
  };

  /* Owner, Dec 5: the site never argues against a play we posted. A model side that opposes a posted
     game line, whether a straight or a ticket leg, stays off Favorite lines. */
  const postedSides = picks => {
    const sides = new Map();
    for (const pick of picks || []) {
      if (pick.posted !== true || pick.community || pick.historicalImport || pick.status === 'withdrawn') continue;
      for (const leg of pick.legs?.length ? pick.legs : [pick]) {
        const side = leg.side || leg.direction, gameId = leg.gameId || pick.gameId;
        if (leg.athleteId || !gameId || !['home', 'away'].includes(side)
          || !['moneyline', 'spread', 'point spread'].includes(leg.marketType || leg.market)) continue;
        if (!sides.has(gameId)) sides.set(gameId, new Set());
        sides.get(gameId).add(side);
      }
    }
    return sides;
  };
  const opposesPosted = (row, sides) => Boolean(!row.athleteId && ['home', 'away'].includes(row.side)
    && ['moneyline', 'point spread'].includes(row.market)
    && sides?.get(row.gameId)?.has(row.side === 'home' ? 'away' : 'home'));

  const favoriteLine = (game, league, prices, picks, now, sides) => {
    const football = FOOTBALL.includes(league);
    const unavailable = /postpon|cancel/i.test(game.status || '');
    const final = !unavailable && (game.completed || game.status === 'final' || game.state === 'post');
    const started = !unavailable && (game.state === 'in' || Date.parse(game.kickoff) <= now);
    const posted = picks.filter(pick => pick.posted === true && !pick.community && !pick.historicalImport && !C.isParlay(pick));
    const chef = pick => Boolean(pick.dailyChefDay || pick.lane === 'chef_pick');
    const official = posted.filter(pick => !pick.entryNote && pick.status !== 'withdrawn'
      && isNum(pick.odds) && Math.abs(pick.odds) >= 100 && bookLabel(pick.book))
      .sort((a, b) => Number(chef(b)) - Number(chef(a)) || String(b.publishedAt).localeCompare(String(a.publishedAt)))[0];
    if (official) {
      const current = !started && !final && !unavailable && C.isOpen(official, now)
        && boardPrice({ ...official, observedAt: official.quotedAt }, game.kickoff, now);
      const result = official.result ? C.pickState(official, now).word : unavailable ? 'Game unavailable'
        : final ? 'Final · grade pending' : started ? 'In play' : '';
      const label = chef(official) ? 'Chef’s Pick' : 'Best Bet';
      return { ...official, title: niceTitle(official.displayTitle || official.title), observedAt: official.quotedAt,
        status: result ? `${label} · ${result}` : label, originalPrice: !current, rankGroup: chef(official) ? 0 : 1 };
    }
    if (posted.some(pick => pick.entryNote || pick.status === 'withdrawn')) return { status: 'Previous line closed' };
    if (unavailable) return { status: /cancel/i.test(game.status) ? 'Cancelled' : 'Postponed' };
    if (final) return { status: 'Final' };
    if (started) return { status: 'Game started' };
    if (!RANKED_LEAGUES.includes(league)) return { status: 'No ranked line' };
    if (!football && game.status && game.status !== 'scheduled') return { status: 'Game unavailable' };
    if (!football && !game.projection) return { status: 'Projection unavailable' };
    if (league === 'NBA' && nbaLineupsPending(game)) return { status: 'Lineup check pending' };
    const current = prices.filter(row => !row.athleteId && ['point spread', 'total points'].includes(row.market)
      && row.state === 'open' && row.freshness !== 'stale' && Date.parse(row.kickoff) === Date.parse(game.kickoff)
      && boardPrice(row, game.kickoff, now));
    const projection = football ? game.v2 : game.projection;
    const noPrice = () => ({ status: 'No fresh line', modelTotal: !projection?.sparse && !game.hold && isNum(projection?.total) ? projection.total : null });
    if ((football && !current.length) || (league === 'CBB' && !freshCbbSpread(game, now))) return noPrice();
    const options = (football ? footballFavorites(current) : basketballFavorites(game, league, now))
      .filter(row => !opposesPosted(row, sides));
    /* Our number's side, shown beside the book's line. Not ranked: the model has not beaten the closing line
       (modelRecord), so only posted plays carry a rank (owner, Nov 30: real, accurate data). */
    const best = options.sort((a, b) => b.score - a.score || b.odds - a.odds || a.title.localeCompare(b.title))[0];
    if (best) return { ...best, status: 'Our number’s side · not a pick', compare: true };
    if (league === 'NBA' && ![game.spreadQuote, game.totalQuote].some(row => row && boardPrice({
      book: row.book, odds: row.homeOdds ?? row.home ?? row.over, observedAt: row.observedAt || row.retrievedAt,
    }, game.kickoff, now))) return noPrice();
    return { status: 'Pass' };
  };

  const footballReview = (rows, games, league, day, now, book, note = '', sides = null) => {
    const eligible = new Map(games.filter(game => C.dayOf(game.kickoff) === day && Date.parse(game.kickoff) > now
      && !game.completed && !['in', 'post'].includes(game.state)
      && !/postpon|cancel|final/i.test(game.status || '')).map(game => [game.id, Date.parse(game.kickoff)]));
    if (book) rows = rows.flatMap(row => {
      if (bookLabel(row.book) === book) return [row];
      const quote = row.books?.find(quote => bookLabel(quote.book) === book && quote.reviewGrade);
      if (!quote) return [];
      const line = row.market === 'point spread' && quote.line > 0 ? `+${quote.line}` : quote.line;
      const title = row.athleteId ? `${row.player} ${row.direction} ${line} ${row.market}`
        : row.title.replace(/[+-]?\d+(?:\.\d+)?$/, String(line));
      return [{ ...row, ...quote, grade: quote.reviewGrade, title }];
    });
    const ranked = rows.filter(row => row.league === league && eligible.get(row.gameId) === Date.parse(row.kickoff)
      && !opposesPosted(row, sides)
      && row.state === 'open' && row.freshness !== 'stale' && isNum(row.grade?.projection) && boardPrice(row, row.kickoff, now))
      .map(row => ({ row, favorite: footballFavorites([row]).length > 0,
        held: row.roleHold || row.priceHold || row.injuryHold || row.grade?.limited }));
    /* By start time: a bigger model edge has not meant a better line (modelRecord). */
    ranked.sort((a, b) => Number(Boolean(a.held)) - Number(Boolean(b.held)) || Date.parse(a.row.kickoff) - Date.parse(b.row.kickoff)
      || a.row.title.localeCompare(b.row.title));
    const list = ranked.map(({ row, favorite, held }) => {
      const chart = row.athleteId && C.playerLineHref({ ...row, book: bookLabel(row.book) });
      const books = (row.books || []).filter(quote => bookLabel(quote.book) && isNum(quote.line)
        && isNum(quote.odds) && Math.abs(quote.odds) >= 100);
      const otherBooks = book ? [] : books.filter(quote => bookLabel(quote.book) !== bookLabel(row.book));
      const status = held ? 'Held' : 'Comparison · not a pick';
      const projection = row.market === 'moneyline' ? pctText(row.grade.projection) : C.fixed(row.grade.projection);
      return `<li class="slate-favorite-row"><span class="slate-rank"></span>
        <span class="slate-matchup"><a href="${esc(chart || '#game/' + encodeURIComponent(row.gameId))}"><b>${esc(row.title)}</b></a><small>${esc(status)}</small></span>
        <span><b>${esc(oddsText(row.odds))} · ${esc(bookLabel(row.book))}</b><small>Checked ${esc(ago(row.observedAt))}</small></span>
        <span><b>Kook’n ${esc(projection)}</b>${row.grade.calibrated && isNum(row.grade.edge) && !held
          ? `<small>${esc(row.grade.edge > 0 ? '+' : '')}${esc(C.fixed(row.grade.edge))} pts vs price need</small>` : ''}</span>
        ${otherBooks.length ? `<span class="slate-prop"><small>Other captured quotes · ${otherBooks.map(q =>
          `${esc(bookLabel(q.book))} ${esc(q.line)} (${esc(oddsText(q.odds))})`).join(' · ')}</small></span>` : ''}</li>`;
    }).join('');
    return section(LEAGUE_NAME[league], list
      ? `${note}<p class="small muted">${ranked.length} lines reviewed</p><ol class="slate-favorites">${list}</ol>`
      : '<p class="small muted">No upcoming matchup has a fresh quote and a model projection for this date.</p>');
  };

  /* How one number moved: [[time, value], ...], drawn as steps with the first and latest written out. */
  const moveChart = (label, points, show = String) => {
    const p = (points || []).filter(x => isNum(x[1])), v = p.map(x => x[1]);
    if (new Set(v).size < 2) return '';
    const low = Math.min(...v), high = Math.max(...v), t = p.map(x => Date.parse(x[0])), span = t[t.length - 1] - t[0] || 1;
    const x = i => (4 + 192 * (t[i] - t[0]) / span).toFixed(1), y = i => (6 + 32 * (high - v[i]) / (high - low)).toFixed(1);
    const path = p.map((_, i) => i ? `H${x(i)}V${y(i)}` : `M${x(0)} ${y(0)}`).join('');
    return `<figure class="mv" role="img" aria-label="${esc(`${label} moved from ${show(v[0])} to ${show(v[v.length - 1])}`)}"><figcaption><small>${esc(label)}</small><b class="num">${esc(show(v[0]))} → ${esc(show(v[v.length - 1]))}</b></figcaption>
      <svg viewBox="0 0 200 44" preserveAspectRatio="none" aria-hidden="true"><path d="${path}H196"/></svg><small>First seen ${esc(whenShort(p[0][0]))}</small></figure>`;
  };
  const lineMoves = (home, away, rows) => {
    const charts = moveChart('Spread', rows.map(r => [r[0], r[1]]), n => favSpread(home, away, n)) + moveChart('Total', rows.map(r => [r[0], r[2]]));
    return charts ? section('How the line has moved', `<div class="mv-grid">${charts}</div>`) : '';
  };
  /* The short list (owner, Dec 30): our posted plays, then the few lines with a reason a reader can check. */
  const shortList = async (selected, tabs) => {
    const [today, best] = await Promise.all([get('app/today.json').catch(() => null), maybe('app/best-lines.json')]);
    if (today) { indexGames(today); setPlayExtras(today); }
    const mine = league => selected === 'ALL' || league === selected, now = Date.now();
    const plays = (today?.picks || []).filter(p => p.posted === true && !p.community && !p.historicalImport && !p.entryNote && p.status !== 'withdrawn' && !p.result
      && !C.isParlay(p) && Date.parse(p.kickoff) > now && C.dayOf(p.kickoff) === etDay() && mine(p.league));
    const lines = (best?.lines || []).filter(x => mine(x.league) && Date.parse(x.kickoff) > now && now - Date.parse(x.checkedAt) <= 4 * 3600000);
    const card = x => {
      const move = x.move?.length ? moveChart('Line', x.move) : '', o = x.other;
      const href = C.playerLineHref({ league: x.league, athleteId: x.athleteId, stat: x.stat, line: x.line, direction: x.direction, book: x.book, gameId: x.gameId });
      return `<article class="bl-card"><a class="bl-top" href="${esc(href || '#game/' + encodeURIComponent(x.gameId))}">${headshot(x.league, x.athleteId, 'sm')}<span><b>${esc(x.name)} ${esc(x.direction)} ${esc(x.line)}</b><small>${esc(x.statName)} · ${esc(x.matchup)} · ${esc(clock(x.kickoff))}</small></span><span class="bl-price"><b class="num">${esc(oddsText(x.odds))}</b><small>${esc(x.book)}</small></span></a>
        <p class="bl-why">${esc(x.reason)}</p>${lastTen(x.last10, x.line, x.direction)}${move}
        <p class="bl-foot">${o && isNum(o.odds) ? `${esc(o.book)}: ${esc(o.line)} at ${esc(oddsText(o.odds))} · ` : ''}Checked ${esc(ago(x.checkedAt))}</p></article>`;
    };
    const nav = [['ALL', 'All sports'], ...FAVORITE_LEAGUES.map(l => [l, l])].map(([key, label]) => [favoritePath(key), label, key]);
    return `${head('Games', 'Favorite lines', 'Our posted plays first, then the few lines with a real reason: a better number at one book, or a teammate who just went out.')}${gameTabs('favorites')}${tabs}
      <div class="chip-scroll">${segLinks(nav, selected)}</div>${plays.length ? section('Our plays today', playCards(plays)) : ''}
      ${lines.length ? section('Lines worth a look', `<div class="bl">${lines.map(card).join('')}</div>`, '', 'Best price of the books we check. Prices move, so check your app.') : ''}
      ${plays.length || lines.length ? '' : empty('Nothing on the list right now', 'We only list a line with a real reason. New prices come in through the day.', 'games')}`;
  };

  views.favoriteLines = async (route = {}) => {
    const selected = FAVORITE_LEAGUES.includes(route.league) ? route.league : 'ALL';
    const leagues = selected === 'ALL' ? FAVORITE_LEAGUES : [selected];
    const now = Date.now(), todayDay = etDay(), day = route.day || todayDay;
    const past = day < todayDay;
    const review = route.review === true;
    const sportsbooks = [['', 'All books'], ['draftkings', 'DraftKings'], ['fanduel', 'FanDuel']];
    const selectedBook = sportsbooks.find(([key]) => key === route.book) || sportsbooks[0];
    const book = selectedBook[0] ? selectedBook[1] : null;
    const path = (league, date) => favoritePath(league, date, review, selectedBook[0]);
    const short = route.review === undefined && route.tab === 'favorites' && !route.day && !route.book;
    const tabs = `<div class="chip-scroll">${segLinks([
      [favoritePath(selected), 'Today’s list', 'short'],
      [favoritePath(selected, route.day, false), 'By game', 'favorites'],
      [favoritePath(selected, route.day, true, selectedBook[0]), 'Every line', 'review'],
    ], short ? 'short' : review ? 'review' : 'favorites')}</div>`;
    if (short) return shortList(selected, tabs);
    const [today, nflPrices, cfbPrices, nba, cbb, sports, record] = await Promise.all([
      get('app/today.json').catch(() => null), !past && leagues.includes('NFL') ? lineData('NFL') : null, !past && leagues.includes('CFB') ? lineData('CFB') : null,
      !review && leagues.includes('NBA') ? maybe('app/nba.json') : null, !review && leagues.includes('CBB') ? maybe('app/cbb.json') : null,
      !review && leagues.some(league => !FOOTBALL.includes(league)) ? maybe('sports.json') : null,
      !review && past ? maybe('app/record.json') : null,
    ]);
    const groupByGame = rows => rows.reduce((groups, row) => {
      const key = row.gameId || row.gameIds?.[0];
      if (!key) return groups;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(row);
      return groups;
    }, new Map());
    const byPrice = groupByGame([...(nflPrices?.lines || []), ...(cfbPrices?.lines || [])]);
    const archivedPicks = [...(record?.picks || []), ...(record?.nbaPicks || []), ...(record?.cbbPicks || [])];
    const sides = postedSides(today?.picks);
    const byPick = groupByGame([...new Map([...archivedPicks, ...(today?.picks || [])].map(pick => [pick.id, pick])).values()]);
    const dayOffset = delta => new Date(Date.parse(`${day}T12:00:00Z`) + delta * 86400000).toISOString().slice(0, 10);
    const sportNav = [['ALL', 'All sports'], ...FAVORITE_LEAGUES.map(league => [league, league])]
      .map(([key, label]) => [path(key, route.day), label, key]);
    const dates = `<nav class="slate-day" aria-label="Slate date"><a class="btn small" href="${esc(path(selected, dayOffset(-1)))}">Previous day</a>
      <label for="favorite-date" class="sr">Slate date in Eastern time</label><input class="select" type="date" id="favorite-date" data-favorite-date value="${esc(day)}">
      <a class="btn small" href="${esc(path(selected, dayOffset(1)))}">Next day</a>
      <a class="btn small" href="${esc(path(selected))}">Today</a></nav>`;
    if (review) {
      const reviews = past ? ['<p>Model reviews show current pregame quotes. <a href="#record">See settled results ›</a></p>']
        : await Promise.all(leagues.map(league => {
          if (FOOTBALL.includes(league)) return footballReview((league === 'NFL' ? nflPrices : cfbPrices)?.lines || [], today?.games || [], league, day, now, book, modelRecord(league, { today }), sides);
          if (['NBA', 'CBB'].includes(league)) return views.basketballEdges(league, { day, book, limit: Infinity, byTime: true });
          return section(LEAGUE_NAME[league], '<p class="small muted">Model review coverage is unavailable for this league.</p>');
        }));
      return `${head('Games', 'Favorite lines', 'Every fresh line our model reviewed, by start time, beside its real record against the closing line. Our posted plays are on Today.')}${gameTabs('favorites')}${tabs}${dates}
        <div class="chip-scroll">${segLinks(sportNav, selected)}</div><nav class="slate-day" aria-label="Sportsbook">
        ${segLinks(sportsbooks.map(([key, label]) => [favoritePath(selected, route.day, true, key), label, key]), selectedBook[0])}</nav>${reviews.join('')}`;
    }
    const teamName = team => team?.shortName || team?.name || team?.abbr || team?.abbreviation || 'TBD';
    const sections = leagues.map(league => {
      const source = league === 'NBA' ? nba : league === 'CBB' ? cbb : FOOTBALL.includes(league) ? today : null;
      const schedule = sports?.leagues?.[league];
      const onDay = game => (game.league || league) === league && C.dayOf(game.kickoff) === day;
      const fixtures = (source?.games || []).filter(onDay);
      const stored = new Map((schedule?.games || []).filter(onDay).map(game => [game.id, game]));
      fixtures.forEach(game => stored.set(game.id, { ...stored.get(game.id), ...game, favoriteDetail: true }));
      const live = liveFor(league, day);
      for (const game of live?.games || []) {
        if (!onDay(game)) continue;
        const prior = stored.get(game.id);
        if (!prior) stored.set(game.id, game);
        else if (Date.parse(prior.kickoff) === Date.parse(game.kickoff))
          stored.set(game.id, { ...prior, status: game.status, state: game.state, completed: game.completed });
        else stored.set(game.id, game);
      }
      const games = [...stored.values()];
      /* Posted plays first (Chef's Pick, then Best Bets), numbered; every other game by start time, unnumbered. */
      const ranked = games.map(game => ({ game, line: favoriteLine(game, league, byPrice.get(game.id) || [], byPick.get(game.id) || [], now, sides) }))
        .sort((a, b) => (a.line.rankGroup ?? 3) - (b.line.rankGroup ?? 3)
          || Date.parse(a.game.kickoff) - Date.parse(b.game.kickoff) || a.game.id.localeCompare(b.game.id));
      const rows = ranked.map(({ game, line }, index) => {
        const teams = game.teams || game;
        const gameLink = game.favoriteDetail ? `#game/${encodeURIComponent(game.id)}`
          : `#games/live?${new URLSearchParams({ sport: league, date: day })}`;
        const link = line.rankGroup < 2 ? `#pick/${encodeURIComponent(line.id)}` : gameLink;
        const nbaProps = nba?.favoriteProps?.[game.providerId || game.id.replace(/^NBA-/, '')] || [];
        const prop = !past && !['Previous line closed', 'Game unavailable'].includes(line.status)
          ? favoriteProp(game, league, byPrice.get(game.id) || [], nbaProps, line, now) : null;
        const propLink = prop && league === 'NBA'
          ? C.playerLineHref({ league, athleteId: prop.athleteId, stat: prop.stat, line: prop.line,
            direction: prop.side, book: bookLabel(prop.book), gameId: game.id }) : gameLink;
        const lineStatus = prop && line.status === 'No fresh line' ? 'No fresh spread or total' : line.status;
        const priceLabel = line.originalPrice ? 'Original posted price' : line.observedAt ? `Checked ${ago(line.observedAt)}` : '';
        return `<li class="slate-favorite-row"><span class="slate-rank">${line.rankGroup != null ? index + 1 : ''}</span>
          <span class="slate-matchup"><a href="${esc(gameLink)}">${esc(teamName(teams.away))} at ${esc(teamName(teams.home))}</a><small>${esc(whenShort(game.kickoff))}</small></span>
          <span>${line.title ? `<a${line.compare ? ' class="plain-link"' : ''} href="${esc(link)}"><b>${esc(line.title)}</b></a>` : isNum(line.modelTotal) ? `<b>Kook’n total ${esc(C.fixed(line.modelTotal, 1))}</b>` : ''}<small class="${line.rankGroup < 2 ? 'slate-posted' : ''}">${esc(lineStatus)}</small></span>
          ${line.title ? `<span class="slate-price"><b>${esc(oddsText(line.odds))} · ${esc(bookLabel(line.book))}</b><small>${esc(priceLabel)}</small></span>` : ''}
          ${prop ? `<span class="slate-prop"><a href="${esc(propLink || gameLink)}"><b>${esc(prop.title)}</b></a><small>Player prop · our number’s side, not a pick · ${esc(oddsText(prop.odds))} · ${esc(bookLabel(prop.book))} · Checked ${esc(ago(prop.observedAt))}</small></span>` : ''}</li>`;
      }).join('');
      const emptySlate = live?.failed ? 'Schedule unavailable for this date.'
        : live?.at || source || schedule ? 'No games listed for this date.' : 'Checking the schedule…';
      return `<section class="kt-page-sec" aria-labelledby="favorite-${league}"><h2 id="favorite-${league}">${esc(LEAGUE_NAME[league])}</h2>
        ${rows ? `${modelRecord(league, { today, nba, cbb })}<ol class="slate-favorites">${rows}</ol>` : `<p class="small muted">${esc(emptySlate)}</p>`}</section>`;
    });
    return `${head('Games', 'Favorite lines', 'Our posted plays come first, numbered: the Chef’s Pick, then the Best Bets. Every other game follows by start time with the book’s line and our number’s side, unranked, beside our model’s real record against the closing line.')}${gameTabs('favorites')}${tabs}${dates}
      <div class="chip-scroll">${segLinks(sportNav, selected)}</div>${sections.join('')}`;
  };

  /* ---------- Game Board (owner, Dec 1: "game projections with leans, highlighted favorites... fun, easy to read data
     for gamblers"). One card per game: Kook'n's projected score and winner pick, Vegas's fair chance, the spread, total
     and moneyline with our lean beside each, upset alerts, our posted plays and who is out. Every read carries its real
     record (football: this season before kickoff; basketball: replayed seasons). Leans are research, never a play. ---------- */
  const BOARD_CSS = `
    .gb-score { display:grid; grid-template-columns:repeat(2, minmax(0,1fr)); gap:8px; margin:8px 0 6px; }
    @media (min-width:640px) { .gb-score { grid-template-columns:repeat(4, minmax(0,170px)); } }
    .gb-stat { display:grid; gap:1px; min-width:0; padding:8px 11px; border:1px solid var(--line); border-radius:12px; background:var(--felt); }
    .gb-stat small { color:var(--dim); font-size:11px; letter-spacing:.06em; text-transform:uppercase; }
    .gb-stat b { font:700 22px/1.05 var(--font-display); }
    .gb-stat i { font-style:normal; color:var(--dim); font-size:12px; }
    .gb-note { margin:2px 0 12px; color:var(--dim); font-size:13px; }
    .gb-rec { margin:4px 0 12px; }
    .mv-grid { display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 260px), 1fr)); } .mv { display: grid; gap: 6px; min-width: 0; margin: 0; padding: 11px 13px; border: 1px solid var(--line); border-radius: 13px; background: var(--felt); }
    .mv figcaption { display: flex; justify-content: space-between; gap: 10px; } .mv small { font-size: 13px; color: var(--dim); } .mv svg { display: block; width: 100%; height: 44px; } .mv path { fill: none; stroke: var(--kookd); stroke-width: 2.5; vector-effect: non-scaling-stroke; }
    .bl { display:grid; gap:12px; grid-template-columns:repeat(auto-fill, minmax(min(100%, 340px), 1fr)); margin-top:10px; }
    .bl-card { display:grid; gap:9px; align-content:start; min-width:0; padding:13px 14px; border:1px solid var(--line); border-radius:16px; background:var(--felt); }
    .bl-top { display:flex; align-items:center; gap:10px; min-width:0; color:var(--chalk); } .bl-top > span:nth-child(2) { display:grid; gap:2px; flex:1; min-width:0; }
    .bl-top b { font:700 19px/1.15 var(--font-display); } .bl-top small, .bl-foot { color:var(--dim); font-size:13px; } .bl-price { display:grid; justify-items:end; gap:2px; text-align:right; }
    .bl-why { margin:0; font-size:15px; line-height:1.4; } .bl-foot { margin:0; }
    .wo { display:grid; gap:3px; padding:9px 0; border-top:1px solid var(--line); color:var(--chalk); } .wo small { color:var(--dim); font-size:13px; }
    .wo-row { display:grid; grid-template-columns:minmax(0,1fr) 96px; align-items:center; gap:8px; } .wo-row i { font-style:normal; font-size:13px; color:var(--dim); }
    .wo-bar { display:block; height:8px; border-radius:99px; background:#4A4A58; } .wo-bar.on { background:var(--kookd); }
    .gb-spot { display:flex; gap:8px; overflow-x:auto; padding:2px 0 8px; margin:4px 0 10px; }
    .gb-spot a { flex:0 0 auto; display:grid; gap:2px; padding:8px 12px; border:1px solid var(--line); border-radius:12px; background:var(--felt); color:var(--chalk); font-size:13px; }
    .gb-spot a b { font:700 15px/1.1 var(--font-display); letter-spacing:.03em; }
    .gb-spot a.up { border-color:rgba(242,65,78,.55); } .gb-spot a.on { border-color:var(--kookd); }
    .gb-spot a:hover { text-decoration:none; background:var(--felt-high); }
    .gb-grid { display:grid; gap:12px; grid-template-columns:repeat(auto-fill, minmax(min(100%, 340px), 1fr)); }
    .gb-card { position:relative; display:grid; gap:10px; min-width:0; padding:12px 13px 11px; border:1px solid var(--line); border-radius:16px;
      background:linear-gradient(160deg, rgba(38, 38, 51,.9), rgba(14, 14, 20,.98)); }
    .gb-card.is-up { border-color:rgba(242,65,78,.5); }
    .gb-card.is-on { border-color:var(--kookd); box-shadow:0 0 0 1px rgba(94, 155, 214,.25) inset; }
    .gb-top { display:flex; justify-content:space-between; gap:8px; align-items:center; color:var(--dim); font-size:12px; letter-spacing:.06em; text-transform:uppercase; }
    .gb-top:hover { text-decoration:none; color:var(--chalk); }
    .gb-top::after { content:""; position:absolute; inset:0; z-index:1; border-radius:16px; }
    .gb-card:hover { border-color:var(--kookd); }
    .gb-top:focus-visible { outline:none; } .gb-top:focus-visible::after { outline:3px solid var(--kookd); outline-offset:2px; }
    .gb-flags { display:flex; gap:6px; flex-wrap:wrap; justify-content:flex-end; }
    .gb-flag { padding:3px 8px; border-radius:999px; font:700 12px/1.2 var(--font-display); letter-spacing:.06em; }
    .gb-flag.up { background:var(--burnt); color:var(--burnt-ink); } .gb-flag.on { background:var(--kookd); color:var(--kookd-ink); }
    .gb-teams { display:grid; gap:6px; }
    .gb-team { display:grid; grid-template-columns:auto minmax(0,1fr) auto; align-items:center; gap:10px; padding:6px 8px; border-radius:12px; border:1px solid transparent; }
    .gb-team.pick { border-color:var(--line-strong); background:var(--kookd-soft); }
    .gb-name { display:grid; gap:1px; min-width:0; }
    .gb-name b { font:700 19px/1.1 var(--font-display); letter-spacing:.02em; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
    .gb-name small { color:var(--dim); font-size:12px; }
    .gb-pts { font:700 30px/1 var(--font-display); font-variant-numeric:tabular-nums; color:var(--dim); }
    .gb-team.pick .gb-pts { color:var(--chalk); }
    .gb-badge { display:inline-block; margin-left:6px; padding:1px 6px; border-radius:6px; background:var(--kookd); color:var(--kookd-ink); font:700 11px/1.4 var(--font-display); letter-spacing:.08em; vertical-align:2px; }
    .gb-meter { display:grid; gap:4px; }
    .gb-bar { display:flex; height:8px; border-radius:99px; overflow:hidden; background:var(--line); }
    .gb-bar span { display:block; height:100%; background:#4A4A58; } .gb-bar span.pick { background:var(--kookd); }
    .gb-meter p { display:flex; justify-content:space-between; gap:8px; margin:0; font-size:12px; color:var(--dim); }
    .gb-meter p b { color:var(--chalk); }
    .gb-lines { display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:6px; }
    .gb-line { display:grid; gap:2px; align-content:start; min-width:0; padding:7px 8px; border:1px solid var(--line); border-radius:11px; background:rgba(11, 11, 16,.55); }
    .gb-line small { color:var(--dim); font-size:11px; letter-spacing:.07em; text-transform:uppercase; }
    .gb-line b { font:700 17px/1.15 var(--font-display); font-variant-numeric:tabular-nums; overflow-wrap:anywhere; }
    .gb-line span { color:var(--dim); font-size:12px; line-height:1.3; overflow-wrap:anywhere; }
    .gb-lean { justify-self:start; margin-top:3px; padding:2px 7px; border:1px solid var(--chalk); border-radius:999px; font:700 12px/1.3 var(--font-display); letter-spacing:.04em; }
    .gb-lean.none { border-color:var(--line); color:var(--dim); font-weight:500; }
    .gb-list { margin:0; font-size:13px; line-height:1.4; }
    .gb-list b { font-weight:700; }
    .gb-on { color:var(--kookd); } .gb-out b { color:var(--burnt-text); } .gb-move, .gb-foot { color:var(--dim); }
    .gb-foot { display:flex; justify-content:space-between; gap:8px; font-size:12px; }
    @media (max-width:380px) { .gb-lines { grid-template-columns:repeat(2, minmax(0,1fr)); } .gb-line.ml { grid-column:1 / -1; } }
  `;
  if (typeof document !== 'undefined' && document.head && document.createElement && !(document.getElementById && document.getElementById('kr-board-css'))) {
    const style = document.createElement('style'); style.id = 'kr-board-css'; style.textContent = BOARD_CSS; document.head.appendChild(style);
  }
  const BOARD_ORDER = ['NFL', 'NBA', 'CFB', 'CBB'];
  const BOARD_NAME = { NFL: 'NFL', NBA: 'NBA', CFB: 'College football', CBB: 'College hoops' };
  const fairHome = (home, away) => {
    const imp = o => o > 0 ? 100 / (o + 100) : -o / (-o + 100);
    if (![home, away].every(o => isNum(o) && Math.abs(o) >= 100)) return null;
    const h = imp(home), a = imp(away);
    return h / (h + a);
  };
  const boardTeam = (t = {}, record = null) => ({ ...t, abbr: t.abbr || t.abbreviation, short: t.shortName || t.name || t.abbreviation, record });
  const winLoss = s => s && isNum(s.wins) && isNum(s.losses) && s.wins + s.losses > 0 ? `${s.wins}–${s.losses}` : null;
  const marginOf = p => isNum(p.margin) ? p.margin : isNum(p.home) && isNum(p.away) ? Math.round((p.home - p.away) * 10) / 10 : null;
  const chanceOf = x => typeof x === 'number' && x >= 0 && x <= 1 ? x : null;
  /* A lean or a Vegas chance needs a line checked within four hours, before the start (the research freshness rule). */
  const LEAN_AGE = 4 * 3600000;
  const current = (q, kickoff, now = Date.now()) => Boolean(q && q.at && now - Date.parse(q.at) <= LEAN_AGE && now - Date.parse(q.at) >= -60000 && Date.parse(kickoff) > now);
  /* Every league's game in one shape: projected score, the book's spread (home line), total and moneyline. */
  const boardGame = g => {
    if (g.nbaSource) {
      const s = g.nbaSource, p = s.projection, sq = s.spreadQuote, tq = s.totalQuote, mq = s.moneylineQuote, f = s.firstQuote || {};
      if (!p) return null;
      return { id: s.id, league: 'NBA', kickoff: s.kickoff, home: boardTeam(s.teams.home), away: boardTeam(s.teams.away),
        proj: { home: p.home, away: p.away, margin: marginOf(p), total: p.total, winProb: chanceOf(p.winProb) },
        spread: sq && isNum(sq.homeLine) ? { home: sq.homeLine, homeOdds: sq.home, awayOdds: sq.away, book: sq.book, at: sq.retrievedAt, first: f.homeLine } : null,
        total: tq ? { line: tq.line, over: tq.over, under: tq.under, book: tq.book, at: tq.retrievedAt, first: f.total } : null,
        ml: mq ? { home: mq.home, away: mq.away, book: mq.book, at: mq.retrievedAt } : null, firstAt: f.retrievedAt,
        out: s.out || {}, homeId: String(s.teams.home.id), awayId: String(s.teams.away.id) };
    }
    if (g.cbbSource) {
      const s = g.cbbSource, p = s.projection, q = freshCbbSpread(s), t = s.firstTotal, st = s.stats || {};
      if (!p) return null;
      return { id: s.id, league: 'CBB', kickoff: s.kickoff, big: s.big || 0,
        home: boardTeam(s.teams.home, winLoss(st.home?.current)), away: boardTeam(s.teams.away, winLoss(st.away?.current)),
        proj: { home: p.home, away: p.away, margin: marginOf(p), total: p.total, winProb: chanceOf(p.winProb) },
        spread: q && isNum(q.homeLine) ? { home: q.homeLine, homeOdds: q.homeOdds, awayOdds: q.awayOdds, book: q.book, at: q.observedAt } : null,
        total: t && isNum(t.line) ? { line: t.line, book: t.book, at: t.capturedAt, opened: true } : null, ml: null };
    }
    const m = g.market || {}, bowl = C.bowlCheckView(g);
    /* A bowl or playoff game whose rosters nobody has cleared keeps its card, with no score, winner or lean. */
    const v = bowl && bowl.held ? {} : g.v2;
    if (!v || (!bowl && marginOf(v) == null)) return null;
    return { id: g.id, league: g.league, kickoff: g.kickoff, live: g.state === 'in', home: boardTeam(g.home), away: boardTeam(g.away), bowl, bowlNote: C.bowlCheckHtml(g),
      proj: { home: v.home, away: v.away, margin: marginOf(v), total: v.total, winProb: chanceOf(v.winProb) },
      spread: isNum(m.spread) ? { home: m.spread, book: m.displayBook || m.book, at: m.retrievedAt, first: isNum(m.spreadOpen) && m.spreadOpen !== m.spread ? m.spreadOpen : null } : null,
      total: isNum(m.total) ? { line: m.total, over: m.overOdds, under: m.underOdds, book: m.displayBook || m.book, at: m.retrievedAt, first: isNum(m.totalOpen) && m.totalOpen !== m.total ? m.totalOpen : null } : null,
      ml: isNum(m.homeML) && isNum(m.awayML) ? { home: m.homeML, away: m.awayML, book: m.displayBook || m.book, at: m.retrievedAt } : null, opened: true };
  };
  /* The reads. The winner pick is the side of the projected margin; an upset call is a pick against the market's
     favorite (fair moneyline, or the spread when there is no moneyline). Leans need a point of daylight on the spread
     and a point and a half on the total; smaller gaps say "close to Vegas". */
  const OUT_MINUTES = 25;
  const boardReads = (b, now = Date.now()) => {
    const p = b.proj, sp = current(b.spread, b.kickoff, now) ? b.spread : null, tt = current(b.total, b.kickoff, now) ? b.total : null;
    /* Under a point apart is a toss-up: a 23-23 card must not wear a PICK badge (Dec 30). */
    const pick = isNum(p.margin) && Math.abs(p.margin) >= 1 ? (p.margin > 0 ? 'home' : 'away') : null;
    const chance = pick && isNum(p.winProb) ? (pick === 'home' ? p.winProb : 1 - p.winProb) : null;
    const vegasHome = current(b.ml, b.kickoff, now) ? fairHome(b.ml.home, b.ml.away) : null;
    const vegasFav = vegasHome != null && Math.abs(vegasHome - .5) > .001 ? (vegasHome > .5 ? 'home' : 'away')
      : sp && sp.home ? (sp.home < 0 ? 'home' : 'away') : null;
    const spreadDiff = sp && isNum(p.margin) ? p.margin + sp.home : null;
    const totalDiff = tt && isNum(p.total) ? p.total - tt.line : null;
    /* The NBA score model itself does not adjust for injuries (scripts/live_line.py meets the line). Dec 1 we replayed about 2,700 NBA games (2024-25 to now):
       an injury-adjusted number moved closer to Vegas but picked no more winners, and its leans still landed about
       half the time, so the baseline stays. Games missing a 25-minute player went like any other night (68% winners
       either way, leans near 50%), so their reads stay on; the card names who is out and the note says what we checked. */
    const own = !b.bowl?.adjusted; /* A number that already meets the book halfway has no lean against it. */
    const missing = Object.values(b.out || {}).flat().some(o => isNum(o.minutes) && o.minutes >= OUT_MINUTES);
    return { pick, chance, vegasHome, vegasFav, missing, pickShown: Boolean(pick), upset: Boolean(pick && vegasFav && pick !== vegasFav),
      spreadLean: own && spreadDiff != null && Math.abs(spreadDiff) >= 1 ? (spreadDiff > 0 ? 'home' : 'away') : null,
      totalLean: own && totalDiff != null && Math.abs(totalDiff) >= 1.5 ? (totalDiff > 0 ? 'over' : 'under') : null };
  };
  /* The measured record behind each read, by league: [won, lost]. */
  const boardRecords = (league, { today, nba, cbb }) => {
    const pair = r => Array.isArray(r) && r.length >= 2 && isNum(r[0]) && isNum(r[1]) && r[0] + r[1] > 0 ? [r[0], r[1]] : null;
    if (['NFL', 'CFB'].includes(league)) {
      const live = (today?.model?.live || []).filter(r => r.league === league && r.summary);
      const season = Math.max(...live.map(r => Number(r.season) || 0));
      const cur = live.filter(r => Number(r.season) === season).sort((a, b) => String(b.model).localeCompare(String(a.model), 'en', { numeric: true }))[0];
      if (!cur) return null;
      const s = cur.summary;
      return { basis: 'this season, posted before kickoff', winner: pair(s.winner), upset: pair(s.upset), side: pair(s.side), total: pair(s.ou) };
    }
    const check = (league === 'NBA' ? nba : cbb)?.modelCheck;
    if (!check) return null;
    const seasons = check.seasons || [];
    return { basis: `replayed over ${seasons.length > 1 ? `the ${seasons[0]}–${String(seasons.at(-1)).slice(-2)} seasons` : `the ${seasons[0]} season`}`,
      winner: pair(check.winner), upset: pair(check.upset), side: pair(check.side), total: pair(check.total) };
  };
  const pctOf = r => r ? Math.round(100 * r[0] / (r[0] + r[1])) : null;
  /* A chance is never shown as a sure thing (owner, Dec 1: "what does this mean?" on a 100% small-school game). */
  const shown = x => Math.min(99, Math.max(1, Math.round(100 * x)));
  const countOf = r => r ? `${r[0].toLocaleString('en-US')}–${r[1].toLocaleString('en-US')}` : '';
  const boardScore = (league, rec, missing) => {
    if (!rec) return '';
    const tile = (label, r) => r ? `<span class="gb-stat"><small>${esc(label)}</small><b>${pctOf(r)}%</b><i>${esc(countOf(r))}</i></span>` : '';
    /* Owner, Dec 4: "If we win 67% of time thats crazy." It names who wins the game, and so does the favorite. Where we
       disagree with the closing favorite, our loss is its win. */
    const [w, l] = rec.winner || [], [uw, ul] = rec.upset || [], favorite = isNum(w) && isNum(uw) ? pctOf([w - uw + ul, l - ul + uw]) : null;
    return `<details class="more-box gb-rec" data-box="rec:${esc(league)}"><summary>How these projections have done${rec.winner ? ` · ${pctOf(rec.winner)}% of winners` : ''}</summary><div class="gb-score" aria-label="${esc(BOARD_NAME[league])} record">${tile('Winner picks', rec.winner)}${tile('Upset alerts', rec.upset)}${tile('Spread leans', rec.side)}${tile('Total leans', rec.total)}</div>
      <p class="gb-note">How our ${esc(BOARD_NAME[league])} model did, ${esc(rec.basis)}. Winner picks only has to name the team that won${favorite ? `, and the Vegas favorite won ${favorite}% of the same games` : ''}. Spread and total leans land about half the time, so treat them as tiebreakers. Our bets are on <a href="#record">Results ›</a>${missing ? ' An injury reaches these numbers through the book’s line, so check who is out.' : ''}</p></details>`;
  };
  /* Posted plays and ticket legs by game, so a card can say "on the card". */
  const postedByGame = picks => {
    const out = new Map();
    const add = (id, text) => { if (!id) return; if (!out.has(id)) out.set(id, []); out.get(id).push(text); };
    (picks || []).forEach(p => {
      if (!p || p.community || p.status === 'withdrawn') return;
      if (Array.isArray(p.legs) && p.legs.length) {
        const word = /daily double/i.test(p.title || '') ? 'Daily Double' : /lotto/i.test(p.title || '') ? 'lotto' : 'parlay';
        p.legs.forEach(l => add(l.gameId, `${niceTitle(l.title || '')} (${word})`));
      } else (p.gameIds || [p.gameId]).forEach(id => add(id, niceTitle(p.displayTitle || p.title || '')));
    });
    return out;
  };
  const sideName = (b, side) => b[side].abbr || b[side].short;
  const boardCard = (b, posted) => {
    const r = boardReads(b), p = b.proj, H = sideName(b, 'home'), A = sideName(b, 'away');
    const held = Boolean(b.bowl && b.bowl.held), bowlNote = b.bowlNote || '';
    if (b.started) {
      /* A started game: the live score up front, our pregame projection beside it (owner, Dec 14). */
      const ls = b.liveScore, fin = ls && ls.completed, wait = ls && ['scheduled', 'delayed'].includes(ls.status), word = fin ? 'Final' : wait ? 'Starting soon' : 'Live';
      const row = side => { const t = b[side], score = ls && isNum(ls.teams?.[side]?.score) ? ls.teams[side].score : null;
        return `<div class="gb-team">${teamMark(t, '', b.league)}<span class="gb-name"><b>${esc(t.short || t.name)}</b>${held ? '' : `<small>Proj ${esc(C.fixed(p[side], 0))}</small>`}</span><span class="gb-pts gb-live-pts">${score === null ? '–' : esc(score)}</span></div>`; };
      return `<article class="gb-card gb-started${fin ? ' is-final' : ''}"><a class="gb-top" href="#game/${esc(b.id)}"><span><b class="gb-live-tag${fin || wait ? ' fin' : ''}">${word}</b> ${esc(ls && !fin && !wait ? String(ls.statusDetail || '').replace(' - ', ' ') : '')}${ls && !fin && !wait ? ' · ' : ''}${esc(b.league)}</span>${(posted.get(b.id) || []).length ? '<span class="gb-flags"><span class="gb-flag on">On the card</span></span>' : ''}</a>
      <div class="gb-teams">${row('away')}${row('home')}</div>
      ${held ? bowlNote : `<p class="gb-proj">Our pregame projection: <b>${esc(A)} ${esc(C.fixed(p.away, 0))}, ${esc(H)} ${esc(C.fixed(p.home, 0))}</b></p>${bowlNote}`}
      <p class="gb-foot"><span>${ls ? 'Score refreshes about every minute' : 'Score loading'}</span><a href="#game/${esc(b.id)}">Game page ›</a></p></article>`;
    }
    const on = posted.get(b.id) || [];
    const time = whenShort(b.kickoff).split(', ').pop();
    const pts = n => isNum(n) ? Math.round(n) : '–';
    const outFor = side => { const list = (b.out || {})[side === 'home' ? b.homeId : b.awayId] || []; return list; };
    const team = side => {
      const t = b[side], pick = r.pickShown && r.pick === side;
      const meta = [t.abbr, t.record].filter(Boolean).join(' · ');
      return `<div class="gb-team${pick ? ' pick' : ''}">${teamMark(t, '', b.league)}<span class="gb-name"><b>${esc(t.short)}${pick ? '<span class="gb-badge">PICK</span>' : ''}</b><small>${esc(meta)}${side === 'home' ? ' · home' : ''}</small></span><span class="gb-pts">${pts(p[side])}</span></div>`;
    };
    const awayShare = isNum(p.winProb) ? 100 - shown(p.winProb) : null;
    const meter = awayShare == null ? '' : `<div class="gb-meter"><div class="gb-bar" role="img" aria-label="Kook'n win chance ${esc(A)} ${awayShare}%, ${esc(H)} ${100 - awayShare}%"><span class="${r.pickShown && r.pick === 'away' ? 'pick' : ''}" style="width:${awayShare}%"></span><span class="${r.pickShown && r.pick === 'home' ? 'pick' : ''}" style="width:${100 - awayShare}%"></span></div>
      <p><span>Kook'n: <b>${esc(r.pick ? sideName(b, r.pick) : 'even')}${r.chance != null ? ` ${shown(r.chance)}%` : ''}</b></span>${r.vegasHome != null ? `<span>Vegas: <b>${esc(sideName(b, r.vegasHome >= .5 ? 'home' : 'away'))} ${shown(Math.max(r.vegasHome, 1 - r.vegasHome))}%</b></span>` : r.vegasFav ? `<span>Vegas favorite: <b>${esc(sideName(b, r.vegasFav))}</b></span>` : ''}</p></div>`;
    const sp = b.spread, tt = b.total, ml = b.ml;
    const bookSpread = sp ? favSpread(H, A, sp.home) : 'No line';
    const old = '<em class="gb-lean none">Old line · no lean</em>';
    /* An adjusted bowl has no lean even when it sits far from the book (USC, Dec 31: 61.5 against 69.5). */
    const near = (gap, least) => `<em class="gb-lean none">${!isNum(gap) || (b.bowl?.adjusted && Math.abs(gap) >= least) ? 'No lean' : 'Close to Vegas'}</em>`;
    const leanSpread = !sp || held ? '' : !current(sp, b.kickoff) ? old : r.spreadLean ? `<em class="gb-lean">Lean ${esc(C.spreadText(sideName(b, r.spreadLean), r.spreadLean === 'home' ? sp.home : -sp.home))}</em>` : near(isNum(p.margin) ? p.margin + sp.home : null, 1);
    const leanTotal = !tt || held ? '' : !current(tt, b.kickoff) ? old : r.totalLean ? `<em class="gb-lean">Lean ${r.totalLean === 'over' ? 'Over' : 'Under'}</em>` : near(isNum(p.total) ? p.total - tt.line : null, 1.5);
    const first = r.pickShown ? r.pick : 'away', second = first === 'home' ? 'away' : 'home';
    const lines = `<div class="gb-lines">
      <div class="gb-line"><small>Spread</small><b>${esc(bookSpread)}</b>${held ? '' : `<span>Kook'n ${esc(C.modelSpread(H, A, p.margin))}</span>`}${leanSpread}</div>
      <div class="gb-line"><small>Total${tt?.opened && b.league === 'CBB' ? ' · opened' : ''}</small><b>${tt ? esc(tt.line) : 'No line'}</b>${held ? '' : `<span>Kook'n ${isNum(p.total) ? esc(C.fixed(p.total, 1)) : '–'}</span>`}${leanTotal}</div>
      <div class="gb-line ml"><small>To win</small>${ml ? `<b>${esc(sideName(b, first))} ${esc(oddsText(ml[first]))}</b><span>${esc(sideName(b, second))} ${esc(oddsText(ml[second]))}</span>` : `<b>–</b><span>${b.league === 'CBB' ? 'Spread only' : 'Not captured'}</span>`}${r.pickShown ? `<em class="gb-lean">Pick ${esc(sideName(b, r.pick))}</em>` : ''}</div></div>`;
    const outs = ['away', 'home'].map(side => { const list = outFor(side); return list.length ? `<b>${esc(sideName(b, side))}:</b> ${list.map(o => `${esc(o.name)}${o.status === 'Doubtful' ? ' (doubtful)' : ''} <span class="gb-move">${esc(o.minutes)} min${o.lastSeason ? ' last season' : ''}</span>`).join(', ')}` : ''; }).filter(Boolean);
    const moves = [sp && isNum(sp.first) ? `spread ${esc(favSpread(H, A, sp.first))} → ${esc(favSpread(H, A, sp.home))}` : '',
      tt && isNum(tt.first) ? `total ${esc(tt.first)} → ${esc(tt.line)}` : ''].filter(Boolean);
    const moveWord = b.opened ? 'Opened' : b.firstAt ? `Since ${esc(whenShort(b.firstAt))}` : 'Moved';
    const checked = (sp || tt || ml || {}).at;
    const flags = `${r.upset ? '<span class="gb-flag up">Upset alert</span>' : ''}${on.length ? '<span class="gb-flag on">On the card</span>' : ''}`;
    return `<article class="gb-card${r.upset ? ' is-up' : ''}${on.length ? ' is-on' : ''}">
      <a class="gb-top" href="#game/${esc(b.id)}"><span>${esc(time)} · ${esc(b.league)}${b.live ? ' · live' : ''}</span><span class="gb-flags">${flags}</span></a>
      <div class="gb-teams">${team('away')}${team('home')}</div>${meter}${lines}${bowlNote}
      ${on.length ? `<p class="gb-list gb-on"><b>On the card</b> · ${on.map(esc).join(' · ')}</p>` : ''}
      ${outs.length ? `<p class="gb-list gb-out"><b>OUT</b> · ${outs.join(' · ')}</p>` : ''}
      ${moves.length ? `<p class="gb-list gb-move">${moveWord}: ${moves.join(' · ')}</p>` : ''}
      <p class="gb-foot"><span>${checked ? `${esc(bookLabel((sp || tt || ml).book) || 'Book')} · ${esc(ago(checked))}` : 'No current line'}</span><a href="#game/${esc(b.id)}">Game page ›</a></p></article>`;
  };
  /* The rest of the college slate, one tappable line a game. */
  const boardRowOf = b => { const ls = b.liveScore, a = ls?.teams?.away?.score, h = ls?.teams?.home?.score;
    return gameRow({ href: `#game/${b.id}`, away: { ...b.away, name: b.away.short }, home: { ...b.home, name: b.home.short }, league: b.league, live: Boolean(b.started && ls && !ls.completed),
      status: b.started ? (ls?.completed ? 'Final' : b.gameStatus) : clock(b.kickoff), score: b.started && isNum(a) && isNum(h) ? `${a}–${h}` : '',
      line: b.spread ? favSpread(b.home.abbr, b.away.abbr, b.spread.home) : '', total: b.total ? C.fixed(b.total.line, 1) : '' }); };
  const gameBoard = async () => {
    const want = l => state.league === 'ALL' || state.league === l;
    const load = (league, path) => state.league === league ? get(path) : want(league) ? maybe(path) : null;
    const [today, nba, cbb, picks] = await Promise.all([want('NFL') || want('CFB') ? get('app/today.json') : null,
      load('NBA', 'app/nba.json'), load('CBB', 'app/cbb.json'), Promise.resolve().then(allPicks).catch(() => [])]);
    const now = Date.now();
    const football = withLive((today?.games || []).filter(g => FOOTBALL.includes(g.league) && want(g.league)));
    const sources = [...football.games.filter(g => !g.completed && !g.statusWord),
      ...[...(nba?.games || []), ...(nba?.startedGames || [])].map(g => ({ nbaSource: g })),
      ...[...(cbb?.games || []), ...(cbb?.startedGames || [])].map(g => ({ cbbSource: g }))];
    let games = sources.flatMap(source => {
      const b = boardGame(source);
      if (!b) return [];
      const hoops = source.nbaSource || source.cbbSource, tip = Date.parse(b.kickoff);
      if (['final', 'canceled', 'cancelled', 'postponed'].includes(hoops?.status)) return [];
      const live = hoops ? ['in_progress', 'delayed', 'suspended'].includes(hoops.status) : b.live;
      if (!live && tip > now) return [b];
      if (!live && now - tip > 6 * 3600000) return [];
      const at = hoops?.projectedAt || (source.nbaSource ? nba : cbb)?.generatedAt;
      if (hoops && !(Date.parse(at) < tip && Date.parse(at) <= now)) return [];
      const snap = liveFor(b.league, C.dayOf(b.kickoff)), liveScore = (snap?.games || []).find(x => x.id === b.id) || null;
      if (liveScore && ['postponed', 'cancelled'].includes(liveScore.status)) return [];
      return [{ ...b, started: true, liveScore, gameStatus: live ? (hoops?.statusDetail || LIVE_WORD[hoops?.status] || source.status || 'Live') : 'Live' }];
    })
      .sort((a, b) => String(a.kickoff).localeCompare(String(b.kickoff)) || String(a.id).localeCompare(String(b.id)));
    const q = state.games.q.trim().toLowerCase();
    if (q) games = games.filter(b => [b.home.abbr, b.home.name, b.home.short, b.away.abbr, b.away.name, b.away.short].some(v => String(v || '').toLowerCase().includes(q)));
    const top = `${head('Games', 'Game board', 'Our number met halfway with the book’s line, so new injury news moves it.')}${gameTabs('upcoming')}`;
    const onDay = d => games.filter(b => C.dayOf(b.kickoff) === d);
    const dayKeys = [...new Set(games.map(b => C.dayOf(b.kickoff)))].sort();
    const day = state.games.upDay === 'all' || dayKeys.includes(state.games.upDay) ? state.games.upDay : dayKeys[0];
    const toolbar = `<div class="toolbar">${dayKeys.length > 1 ? `<div class="chip-scroll">${seg('gup', [...dayKeys.map(d => [d, `${whenShort(onDay(d)[0].kickoff).split(',')[0]} · ${onDay(d).length}`]), ['all', `All · ${games.length}`]], day)}</div>` : ''}${teamSearch()}</div>`;
    if (!games.length) return `${top}${toolbar}${empty(q ? 'No game matches' : 'No upcoming games', q ? 'Try a team name or abbreviation.' : 'The next slate shows up here once it is scheduled.', 'games')}`;
    const list = q || day === 'all' ? games : onDay(day);
    const posted = postedByGame(picks);
    const spot = list.filter(b => !b.started && (posted.has(b.id) || boardReads(b).upset)).slice(0, 10);
    const spotlight = spot.length ? `<div class="gb-spot" aria-label="Spotlight">${spot.map(b => { const r = boardReads(b), on = posted.has(b.id);
      return `<a class="${on ? 'on' : 'up'}" href="#game/${esc(b.id)}"><b>${esc(sideName(b, 'away'))} at ${esc(sideName(b, 'home'))}</b><span>${on ? 'On the card' : `Upset alert: ${esc(sideName(b, r.pick))}`} · ${esc(whenShort(b.kickoff).split(', ').pop())}</span></a>`; }).join('')}</div>` : '';
    const sections = BOARD_ORDER.map(league => {
      /* Games no book has priced (small-school opponents) go last; there is nothing to bet or lean on. */
      const rows = list.filter(b => b.league === league).sort((a, b) => Number(Boolean(b.started)) - Number(Boolean(a.started)) || Number(!(a.spread || a.total || a.ml)) - Number(!(b.spread || b.total || b.ml)));
      if (!rows.length) return '';
      if (league === 'CBB') rows.sort((a, b) => Number(posted.has(b.id)) - Number(posted.has(a.id)) || Number(Boolean(b.started)) - Number(Boolean(a.started)) || (b.big || 0) - (a.big || 0));
      const limit = q ? rows.length : league === 'CBB' ? (state.league === 'CBB' ? 12 : 4) : league === 'CFB' ? 12 : 16;
      const first = rows.slice(0, limit), rest = rows.slice(limit);
      return `<section class="section" id="board-${league.toLowerCase()}"><div class="section-head"><h2>${esc(BOARD_NAME[league])} · ${rows.length}</h2></div>
        ${boardScore(league, boardRecords(league, { today, nba, cbb }), rows.some(b => !b.started && boardReads(b).missing))}
        <div class="gb-grid">${first.map(b => boardCard(b, posted)).join('')}</div>
        ${rest.length ? `<details class="more-box"><summary>All ${rows.length} ${esc(BOARD_NAME[league])} games</summary>${league === 'CBB' ? `<div class="today-game-list">${rest.sort((a, b) => String(a.kickoff).localeCompare(String(b.kickoff))).map(boardRowOf).join('')}</div>`
          : `<div class="gb-grid">${rest.map(b => boardCard(b, posted)).join('')}</div>`}</details>` : ''}</section>`;
    }).join('');
    return `${top}${toolbar}${spotlight}${sections}`;
  };
  views.gameBoard = gameBoard;
  views.games = async route => {
    const tab = route.tab || 'upcoming';
    if (tab === 'favorites') {
      setLeague(FAVORITE_LEAGUES.includes(route.league) ? route.league : 'ALL');
      return views.favoriteLines(route);
    }
    if (route.league) setLeague(route.league);
    if (tab === 'upcoming' && ['ALL', 'NFL', 'CFB', 'NBA', 'CBB'].includes(state.league)) return gameBoard();
    const tabs = gameTabs(tab);
    const football = FOOTBALL.includes(state.league) || state.league === 'ALL';
    const intro = tab === 'live' ? 'Scores refresh about once a minute.' : tab === 'final' ? 'Final scores vs. our projections.' : football || state.league === 'NBA' ? 'Projected scores and the latest lines we captured.' : 'Scores and schedules.';
    const top = `${head('Games', tab === 'live' ? 'Live and scores' : tab === 'final' ? 'Recent finals' : 'Upcoming games', intro)}${tabs}`;
    if (tab === 'live') return top + await gamesLive(route.day ? { day: route.day } : {});
    if (state.league === 'NBA') {
      let data;
      try { data=await get('app/nba.json'); }
      catch (_) { return `${head('NBA Games','NBA games','')}${tabs}<p>NBA games could not be loaded. Please try again.</p>`; }
      const window=projectionWindow((data.games || []).filter(g => tab === 'final' ? g.status === 'final' : g.status !== 'final' && Date.parse(g.kickoff) >= Date.now()),tab==='final');
      const rows=window.rows;
      return `${head('NBA Games', tab === 'final' ? 'NBA finals' : 'NBA games', 'The book’s spread, total and win price. Tap a game for player lines.')}${tabs}${window.html}<div class="projs">${rows.map(g => bballCard(g)).join('')}</div>${rows.length ? '' : '<p class="small muted">No matching NBA games are stored.</p>'}<p><a href="#today?sport=NBA">NBA plays, player lines & trends ›</a></p>`;
    }
    if (!FOOTBALL.includes(state.league) && state.league !== 'ALL') return `${top}${await gamesLive({status:tab==='final' ? 'final' : 'scheduled'})}`;
    const [today,nba,cbb]=await Promise.all([get('app/today.json'),state.league==='ALL' ? maybe('app/nba.json') : null,state.league==='ALL' ? maybe('app/cbb.json') : null]);
    const merged = withLive((today.games || []).filter(inLeague));
    const nbaRows = (nba?.games || []).map(g => ({id:g.id,league:'NBA',kickoff:g.kickoff,completed:g.status === 'final',home:{...g.teams.home,abbr:g.teams.home.abbreviation},away:{...g.teams.away,abbr:g.teams.away.abbreviation},nbaSource:g}));
    const cbbRows=(cbb?.games || []).filter(g=>g.projection && Date.parse(g.kickoff)>Date.now()).map(g=>({id:g.id,league:'CBB',kickoff:g.kickoff,home:{...g.teams.home,abbr:g.teams.home.abbreviation},away:{...g.teams.away,abbr:g.teams.away.abbreviation},cbbSource:g}));
    let games = [...new Map([...merged.games,...nbaRows,...cbbRows].map(g => [g.id,g])).values()];
    const q = state.games.q.trim().toLowerCase();
    if (q) games = games.filter(g => [g.home.abbr, g.home.name, g.away.abbr, g.away.name].some(v => String(v || '').toLowerCase().includes(q)));
    const search = `<div class="grow"><label class="sr" for="gq">Find a team</label><input id="gq" class="search" type="search" placeholder="Find a team" value="${esc(state.games.q)}" data-input="gq" autocomplete="off" maxlength="80"></div>`;
    const byDay = (list, title = null) => {
      const days = new Map();
      list.forEach(g => { const d = dayLabel(g.kickoff); if (!days.has(d)) days.set(d, []); days.get(d).push(g); });
      return [...days.entries()].map(([d, l]) => `<p class="eyebrow" style="margin:18px 0 10px">${esc(title ? `${title} · ${d}` : d)}</p><div class="projs">${l.map(g => navCard(g, { compact: true, ranks: false })).join('')}</div>`).join('');
    };
    if (tab === 'final') {
      games = games.filter(g => g.completed).sort((a, b) => String(b.kickoff).localeCompare(String(a.kickoff)));
      const shown = state.games.all ? games : games.slice(0, 60);
      return `${top}<div class="toolbar">${search}</div>${liveStamp(merged.refreshed)}${shown.length ? byDay(shown) : empty(q ? 'No final matches' : 'No recent finals', q ? 'Try a team name or abbreviation.' : 'Finals from the last few days appear here.', 'games')}
        ${games.length > shown.length ? `<p style="margin-top:12px"><button type="button" class="btn" data-all-games>Show all ${games.length} finals</button></p>` : ''}`;
    }
    return gameBoard();
  };
  const LIVE_WORD = { in_progress: 'Live', final: 'Final', scheduled: 'Scheduled', postponed: 'Postponed', delayed: 'Delayed', suspended: 'Suspended', cancelled: 'Cancelled', canceled: 'Cancelled' };
  const gamesLive = async (opts = {}) => {
    const [sports, todayRaw, history] = await Promise.all([maybe('sports.json'), maybe('app/today.json'), maybe('market-lab.json')]);
    const today = todayRaw || {};
    const day = opts.day || (state.games.day && [etDay(-1), etDay(), etDay(1)].includes(state.games.day) ? state.games.day : etDay());
    const leagues = state.league === 'ALL' ? Object.keys(LIVE) : [state.league];
    const status = opts.status || (opts.day ? 'all' : state.games.status);
    const controls = `<div class="toolbar">${seg('gday', [[etDay(-1), 'Yesterday'], [etDay(), 'Today'], [etDay(1), 'Tomorrow']], day)}${opts.status ? '' : seg('gstatus', [['all', 'All'], ['live', 'Live'], ['final', 'Final']], status)}${teamSearch()}</div>`;
    let failed = 0;
    const recent = (game, league) => {
      if (!['MLB', 'NHL'].includes(league)) return '';
      const teams = game.teams || {};
      const parts = ['away', 'home'].map(side => {
        const team = teams[side] || {};
        const rows = ((history || {}).recentResults || []).filter(row => row.league === league
          && Date.parse(row.kickoff) < Date.parse(game.kickoff)
          && [row.home?.id, row.away?.id].map(String).includes(String(team.id))).slice(0, 5).reverse();
        if (!rows.length) return '';
        return `<div><b>${esc(team.abbreviation || team.abbr || '')} · last ${rows.length} stored</b><div class="pill-row">${rows.map(row => {
          const home = String(row.home.id) === String(team.id), scored = home ? row.homeScore : row.awayScore;
          const allowed = home ? row.awayScore : row.homeScore, opponent = home ? row.away : row.home;
          return `<span class="pill"><small>${esc((opponent.abbreviation || opponent.shortName || '').slice(0, 12))}</small> <b class="${scored > allowed ? 'green' : scored < allowed ? 'red' : ''}">${esc(scored)}–${esc(allowed)}</b> <small>${esc(dayLabel(row.kickoff))}</small></span>`;
        }).join('')}</div></div>`;
      }).filter(Boolean);
      return parts.length ? `<details class="more-box" data-box="history:${esc(game.id)}" style="margin:-4px 0 8px"><summary>Recent team results</summary><div>${parts.join('')}<p class="small muted" style="margin-top:6px">Recorded finals only, not a complete season. Includes any preseason games we have.</p></div></details>` : '';
    };
    const blocks = leagues.map(league => {
      let stored;
      if (FOOTBALL.includes(league)) stored = (today.games || []).filter(g => g.league === league).map(g => { const pp = !g.completed && /postpon|cancel/i.test(String(g.status || ''));
        return { id: g.id, providerId: g.id.split('-').slice(1).join('-'), league, kickoff: g.kickoff, date: L.dayOf(g.kickoff), status: g.completed ? 'final' : pp ? (/cancel/i.test(g.status) ? 'cancelled' : 'postponed') : g.state === 'in' ? 'in_progress' : 'scheduled',
          statusDetail: g.status, teams: { home: { ...g.home, abbreviation: g.home.abbr, score: pp ? null : g.home.score }, away: { ...g.away, abbreviation: g.away.abbr, score: pp ? null : g.away.score } } }; });
      else stored = (((sports || {}).leagues || {})[league] || {}).games || [];
      stored = stored.filter(g => (g.date || L.dayOf(g.kickoff)) === day);
      /* Ask the scoreboard for every sport and day shown, even when nothing is stored yet. */
      const snap = liveFor(league, day);
      if (snap && snap.failed && !snap.at) failed += 1;
      let merged = snap ? L.mergeGames(stored.map(g => ({ ...g, date: g.date || day })), snap, day) : stored;
      const isLive = g => ['in_progress', 'delayed', 'suspended'].includes(g.status) || g.state === 'in';
      const isFinal = g => g.status === 'final' || g.completed;
      const q=String(state.games.q || '').trim().toLowerCase();
      if(q) merged=merged.filter(g=>['home','away'].some(side=>Object.values((g.teams || {})[side] || {}).some(v=>String(v).toLowerCase().includes(q))));
      if(status==='scheduled') merged=merged.filter(g=>g.status==='scheduled' && Date.parse(g.kickoff)>Date.now());
      if (status === 'live') merged = merged.filter(isLive);
      if (status === 'final') merged = merged.filter(isFinal);
      if (!merged.length) return '';
      return section(LEAGUE_NAME[league] || league, `${liveStamp(snap ? { ...snap, asked: true } : { asked: true })}<div class="games-list">${merged.map(g => {
        const teams = g.teams || {};
        const sc = g.scores || {};
        const scoreOf = side => sc[side] ?? teams[side]?.score ?? null;
        const live = isLive(g), final = isFinal(g);
        const t = side => ({ name: teams[side]?.name || teams[side]?.shortName, abbr: teams[side]?.abbreviation || teams[side]?.abbr, color: teams[side]?.color, logo: teams[side]?.logo, id: teams[side]?.id });
        const word = final ? (g.statusDetail && g.statusDetail !== 'Final' ? g.statusDetail : 'Final') : live ? (g.statusDetail || 'Live') : g.status && g.status !== 'scheduled' ? (LIVE_WORD[g.status] || g.statusDetail || g.status) : whenShort(g.kickoff);
        return `<div class="game-row" style="grid-template-columns:minmax(0,1fr) auto"><div class="teams"><div class="team">${teamMark(t('away'), 'sm', league)}<span class="name">${esc(t('away').name || '')}</span><span class="score num">${esc(scoreOf('away') ?? '')}</span></div><div class="team">${teamMark(t('home'), 'sm', league)}<span class="name">${esc(t('home').name || '')}</span><span class="score num">${esc(scoreOf('home') ?? '')}</span></div></div>
          <p class="game-meta" style="align-self:center;text-align:right">${live ? '<span class="live-dot"></span>' : ''}${esc(word)}${(FOOTBALL.includes(league) || (['NBA', 'CBB'].includes(league) && stored.some(row => row.id === g.id))) ? `<br><a href="#game/${esc(g.id)}">Game page</a>` : g.source && /^https:\/\//.test(g.source.url || '') ? `<br><a href="${esc(g.source.url)}" target="_blank" rel="noopener">ESPN ↗</a>` : ''}</p></div>
          ${g.status === 'scheduled' && g.pregameOdds && snap && L.freshness(snap) === 'fresh' && Date.parse(g.kickoff) > Date.now() ? `<details class="more-box" data-box="pregame:${esc(g.id)}" style="margin:-4px 0 8px"><summary>Pregame lines · ${esc(g.pregameOdds.book)}</summary><div class="pill-row">${g.pregameOdds.rows.map(r => `<span class="pill">${esc(['away', 'home'].includes(r.side) ? ((g.teams || {})[r.side] || {}).abbreviation || r.side : r.side === 'over' ? 'Over' : 'Under')} ${esc(r.market)} ${r.line != null ? esc(r.market === 'Spread' ? C.signed(r.line) : r.line) + ' ' : ''}<b>${esc(oddsText(r.price))}</b></span>`).join('')}</div><p class="small muted" style="margin-top:6px">ESPN-supplied pregame quotes · checked ${esc(ago(new Date(snap.at).toISOString()))}. Book update time unavailable. Confirm in your sportsbook; these are not in-play odds or picks.</p></details>` : ''}${recent(g, league)}`;
      }).join('')}</div>`);
    }).join('');
    const none = failed === leagues.length ? empty('Score feed unavailable', 'The live scoreboard did not answer. Saved scores show when we have them. <button type="button" class="btn small" data-retry>Try again</button>', 'games')
      : empty(status === 'all' ? `No games ${day === etDay() ? 'today' : day === etDay(-1) ? 'yesterday' : 'tomorrow'}` : `No ${status} games`, 'Nothing on the schedule for this sport and filter.', 'games');
    return `${opts.day ? '' : controls}${blocks || `<div style="margin-top:14px">${none}</div>`}`;
  };

  views.game = async route => {
    const back = '<a class="back" href="#games">← Games</a>';
    const league = /^(NBA|CBB)-/.exec(route.id)?.[1];
    if (league) {
      const [detail, today] = await Promise.all([get(`app/games/${route.id}.json`).catch(() => null), maybe('app/today.json')]);
      let game = detail?.game || (await maybe('sports.json'))?.leagues?.[league]?.games?.find(g => g.id === route.id);
      if (!game) return head(league, 'Matchup unavailable', 'This game is outside the stored schedule.', back);
      // A scoreboard update changes the score and clock, never the saved numbers.
      const gameDay = C.dayOf(game.kickoff);
      const checkScore = game.status !== 'final' && [etDay(), etDay(-1)].includes(gameDay);
      const snap = checkScore ? liveFor(league, gameDay) : null;
      const score = snap?.games?.find(row => row.id === game.id && Date.parse(row.kickoff) === Date.parse(game.kickoff)
        && ['away', 'home'].every(side => String(row.teams[side].id) === String(game.teams[side].id)));
      if (score && score.status !== 'scheduled') game = { ...game, status: score.status, statusDetail: score.statusDetail,
        scores: { home: score.teams.home.score, away: score.teams.away.score } };
      if (today) { indexGames(today); setPlayExtras(today); }
      const picks = (today?.picks || []).filter(p => p.posted !== false), props = league === 'NBA' && detail ? await C.nbaMatchupProps(get, detail, route.id) : null;
      const pregame = (!game.status || game.status === 'scheduled') && Date.parse(game.kickoff) > Date.now();
      const projection = bballPregameProjection(game, detail?.generatedAt);
      return `${back}${head(league === 'NBA' ? 'NBA' : 'College basketball', `${bballTeam(game, 'away').name} at ${bballTeam(game, 'home').name}`, '')}${bballCard(game, { big: true, link: false, projection })}
        ${pregame ? '' : `${checkScore ? liveStamp({ ...snap, asked: true }) : ''}<p class="small"><a href="#games/live?sport=${league}">Live scores ›</a></p>${bballNumbers(game, projection, detail?.generatedAt)}`}
        ${gamePlays(game, picks) || (pregame ? '<p class="gp-none">No play from me in this game yet. If I find one, it shows up here and in Discord.</p>' : '')}
        ${pregame ? lineMoves(bballTeam(game, 'home').abbr, bballTeam(game, 'away').abbr, detail?.lineHistory || []) : ''}${basketballProps(league, game, detail || {}, props, picks)}${bballOut(game)}${pregame ? bballWithout(game, detail?.without) : ''}${bballTeams(game)}${pregame ? bballNumbers(game, projection, detail?.generatedAt) : ''}`;
    }
    return head('', 'Game page not available', 'This matchup is outside the stored basketball schedule.', back);
  };
  views.team = async route => {
    const league = route.league;
    const back = `<a class="back" href="#research/players?view=defense&pl=${esc(league)}">← Defenses</a>`;
    const [teams, detail, today, index] = await Promise.all([teamDirectory(league), maybe(`app/teams/${league}/${route.id}.json`), get('app/today.json'), maybe(`app/players/${league}.json`)]);
    indexGames(today);
    const team = detail || ((teams || {}).teams || {})[route.id];
    if (!team) return head('', 'Team not found', 'No stored games for this team.', back);
    const abbr = id => (((teams || {}).teams || {})[id] || {}).abbr || id;
    const season = ((teams || {}).defense || {}).season || index?.season;
    const played = ((detail || {}).games || []).filter(g => g.season === season);
    const wins = played.filter(g => g.pf > g.pa).length, losses = played.filter(g => g.pf < g.pa).length, ties = played.filter(g => g.pf === g.pa).length;
    const cover = g => {
      if (!g.close || g.close.spread == null || g.home == null) return null;
      const m = g.pf - g.pa + (g.home ? g.close.spread : -g.close.spread);
      return m > 0 ? 'Covered' : m < 0 ? 'Missed' : 'Push';
    };
    const ats = played.map(cover).filter(Boolean);
    const atsText = ats.length ? `${ats.filter(x => x === 'Covered').length}–${ats.filter(x => x === 'Missed').length}${ats.includes('Push') ? `–${ats.filter(x => x === 'Push').length}` : ''} against the spread` : '';
    const games = withLive((today.games || []).filter(g => g.league === league && [g.home.id, g.away.id].includes(String(route.id))).sort((a, b) => String(a.kickoff).localeCompare(String(b.kickoff)))).games;
    const ranks = ['WR', 'RB', 'TE', 'QB'].map(pos => [pos, C.rankOf(defenseRows(teams, league), route.id, pos, pos === 'QB' ? 'passYds' : pos === 'RB' ? 'rushYds' : 'recYds')]).filter(([, r]) => r);
    const roster = ((index || {}).players || []).filter(p => String(p[3]) === String(route.id) && String(p[5] || '') >= `${season}-08-01`).sort((a, b) => (b[6] || 0) - (a[6] || 0)).slice(0, 40);
    const allowed = ((detail || {}).defense || []).filter(d => d.season === season).slice().reverse();
    const results = played.length ? `<div class="table-wrap"><table class="t"><thead><tr><th>Game</th><th class="n">Score</th><th class="n">Close</th><th class="n">ATS</th><th class="n">Yds</th><th class="n">Allowed</th></tr></thead><tbody>${played.slice().reverse().map(g => {
      const c = cover(g);
      return `<tr><td><a href="#game/${esc(g.gameId)}">${esc(String(g.date).slice(5))}</a> ${g.home === false ? '@' : g.home === null ? 'neutral' : 'vs'} ${esc(abbr(g.opp))}</td><td class="n ${g.pf > g.pa ? 'green' : g.pf < g.pa ? 'red' : ''}">${g.pf > g.pa ? 'W' : g.pf < g.pa ? 'L' : 'T'} ${esc(g.pf)}–${esc(g.pa)}</td>
        <td class="n">${g.close && g.close.spread != null && g.home != null ? esc(C.signed(g.home === false ? -g.close.spread : g.close.spread)) : '<span class="muted" title="Neutral site: the listed home side was not stored">–</span>'}</td><td class="n ${c === 'Covered' ? 'green' : c === 'Missed' ? 'red' : ''}">${esc(c || '–')}</td><td class="n">${esc((g.off || {}).yards ?? '–')}</td><td class="n">${esc((g.def || {}).yards ?? '–')}</td></tr>`;
    }).join('')}</tbody></table></div>` : `<p class="muted small">${detail ? 'Results appear after the first game.' : 'Game-by-game results are stored for FBS teams only.'}</p>`;
    return `${back}<div class="page-head" style="display:flex;gap:14px;align-items:center">${teamMark({ ...team, id: route.id }, 'xl', league)}<div><p class="eyebrow">${esc(league === 'CFB' ? 'College football' : 'NFL')}</p><h1>${esc(team.name)}</h1>
        <p class="sub">${played.length ? `${esc(season)}: <b>${wins}–${losses}${ties ? `–${ties}` : ''}</b>${atsText ? ` · ${esc(atsText)}` : ''}` : `${esc(season || '')} season`}</p></div></div>
      ${section('Upcoming and recent', `<div class="projs">${games.map(g => navCard(g)).join('') || '<p class="muted">No games in the current window.</p>'}</div>`)}
      ${section('This season', results, '', 'Close is the closing spread for this team. ATS is whether they covered it.')}
      ${ranks.length ? section('What this defense allows', `<div class="kpis">${ranks.map(([pos, r]) => { const tone = C.rankTone(r.rank, r.of); return `<div class="kpi"><small>${esc(pos)} ${pos === 'QB' ? 'pass' : pos === 'RB' ? 'rush' : 'rec'} yds</small><b class="num ${tone === 'soft' ? 'green' : tone === 'tough' ? 'red' : ''}">${esc(C.fixed(r.value))}</b><span>rank ${esc(r.rank)} of ${esc(r.of)}${tone === 'soft' ? ' · soft' : tone === 'tough' ? ' · tough' : ''}</span></div>`; }).join('')}</div>
        ${allowed.length ? `<details class="more-box" style="margin-top:12px"><summary>Game by game</summary><div class="table-wrap"><table class="t"><thead><tr><th>Game</th><th class="n">QB pass yds</th><th class="n">RB rush yds</th><th class="n">WR rec yds</th><th class="n">TE rec yds</th></tr></thead><tbody>${allowed.map(d => `<tr><td><a href="#game/${esc(d.gameId)}">${esc(String(d.date).slice(5))}</a> ${esc(abbr(d.opp))}</td><td class="n">${esc((d.allowed.QB || {}).passYds ?? '–')}</td><td class="n">${esc((d.allowed.RB || {}).rushYds ?? '–')}</td><td class="n">${esc((d.allowed.WR || {}).recYds ?? '–')}</td><td class="n">${esc((d.allowed.TE || {}).recYds ?? '–')}</td></tr>`).join('')}</tbody></table></div></details>` : ''}`,
        `<a class="more" href="#research/players?view=defense&pl=${esc(league)}">All defenses →</a>`, 'Per game this season. Rank 1 allows the least.') : ''}
      ${section('Players this season', roster.length ? `<div class="list-links cols">${roster.map(p => `<a href="#player/${esc(league)}/${esc(p[0])}"><span class="with-art">${headshot(league, p[0], 'sm', team)}<span><b>${esc(p[1])}</b> <span class="muted small">${esc(p[2] || '')}</span></span></span><small>${esc(p[6] || 0)} game${Number(p[6]) === 1 ? '' : 's'} stored →</small></a>`).join('')}</div>` : '<p class="muted small">Players appear after their first stat line.</p>')}`;
  };
  views.gamesLive = gamesLive;
  const nbaSummaryGame = g => {
    const now = Date.now(), tip = Date.parse(g.kickoff), delayed = g.status === 'scheduled' && tip <= now;
    const live = g.status === 'in_progress', final = g.status === 'final';
    const fresh = q => q && g.status === 'scheduled' && now < tip && now - Date.parse(q.retrievedAt) >= 0 && now - Date.parse(q.retrievedAt) <= 14400000;
    const team = side => { const t = g.teams[side]; return { ...t, name: t.shortName || t.name || t.displayName || t.abbreviation, abbr: t.abbreviation }; };
    const away = team('away'), home = team('home');
    return gameRow({ href: `#game/${g.id}`, away, home, league: 'NBA', live,
      status: delayed ? 'Starting' : live ? 'Live' : final ? 'Final' : clock(g.kickoff),
      score: (live || final) && isNum(g.scores?.away) && isNum(g.scores?.home) ? `${g.scores.away}–${g.scores.home}` : '',
      line: fresh(g.spreadQuote) ? favSpread(home.abbr, away.abbr, g.spreadQuote.homeLine) : '', total: fresh(g.totalQuote) ? C.fixed(g.totalQuote.line, 1) : '' });
  };
  /* Today's every-game list: one compact row per NBA game on today's slate, in start order. */
  views.nbaGameRows = data => (data?.games || []).filter(g => C.dayOf(g.kickoff) === etDay())
    .sort((a, b) => String(a.kickoff).localeCompare(String(b.kickoff))).map(nbaSummaryGame);
  views.cbbGameRows = data => (data?.games || []).filter(g => C.dayOf(g.kickoff) === etDay()).sort((a, b) => String(a.kickoff).localeCompare(String(b.kickoff))).map(cbbSlateRow);
  views.basketballEdges = async (league, { type, q, day, book, preview = false, limit = 40, byTime = false } = {}) => {
    const [schedule, props] = await Promise.all([
      maybe(`app/${league.toLowerCase()}.json`),
      league === 'NBA' && type !== 'games' ? maybe('app/nba-props.json') : null,
    ]);
    const now = Date.now();
    const matches = (...fields) => !q || C.researchMatches(q, ...fields);
    const upcoming = (kickoff, observedAt) => Date.parse(kickoff) > now
      && now - Date.parse(observedAt) >= 0 && now - Date.parse(observedAt) <= 14400000;
    const validOdds = value => isNum(value) && Math.abs(value) >= 100;
    const games = (schedule?.games || []).filter(g => (!g.status || g.status === 'scheduled') && (!day || C.dayOf(g.kickoff) === day));
    const teams = g => [g.teams.away, g.teams.home].map(t => t.abbreviation || t.name);
    const title = g => teams(g).join(' at ');
    const comparisons = [];
    for (const g of games) {
      if (type === 'props' || !g.projection) continue;
      const [away,home] = teams(g), p = g.projection;
      const margin = p.margin ?? (isNum(p.home) && isNum(p.away) ? p.home-p.away : null);
      const spread = league === 'NBA' ? g.spreadQuote : freshCbbSpread(g, now);
      const observedAt = spread?.observedAt || spread?.retrievedAt;
      if (spread?.book && (!book || bookLabel(spread.book) === book) && upcoming(g.kickoff, observedAt) && isNum(margin) && isNum(spread.homeLine)
          && validOdds(spread.homeOdds ?? spread.home) && validOdds(spread.awayOdds ?? spread.away)
          && matches(title(g), ...Object.values(g.teams).map(t => t.name), league, 'spread')) {
        const gap = margin + spread.homeLine;
        const homePrice = oddsText(spread.homeOdds ?? spread.home), awayPrice = oddsText(spread.awayOdds ?? spread.away);
        const price = day || spread.homeLine === 0 ? `${home} ${homePrice} / ${away} ${awayPrice}` : spread.homeLine < 0 ? homePrice : awayPrice;
        comparisons.push({ name:title(g), kickoff:g.kickoff, market:'Spread', model:C.modelSpread(home,away,margin),
          line:C.modelSpread(home,away,-spread.homeLine), price, book:spread.book, observedAt,
          gap:Math.abs(gap), difference:Math.abs(gap)<.05 ? 'Same line' : `${C.fixed(Math.abs(gap))} toward ${gap>0 ? home : away}`, href:`#game/${g.id}` });
      }
      const total = league === 'NBA' && g.totalQuote;
      if (total?.book && (!book || bookLabel(total.book) === book) && upcoming(g.kickoff, total.retrievedAt) && isNum(total.line) && isNum(p.total)
          && validOdds(total.over) && validOdds(total.under)
          && matches(title(g), ...Object.values(g.teams).map(t => t.name), league, 'total')) {
        const gap = p.total-total.line;
        comparisons.push({ name:title(g), kickoff:g.kickoff, market:'Total', model:C.fixed(p.total), line:total.line,
          price:`O ${oddsText(total.over)} / U ${oddsText(total.under)}`, book:total.book, observedAt:total.retrievedAt,
          gap:Math.abs(gap), difference:`${gap>0 ? '+' : ''}${C.fixed(gap)}`, href:`#game/${g.id}` });
      }
    }
    const gameById = new Map(games.map(g => [String(g.providerId || g.id?.replace(/^NBA-/, '')), g]));
    // Search and the dedicated NBA tab share the same complete data as the charts.
    const fullQuotes = league === 'NBA' && type !== 'games' && (!preview || q)
      ? await C.nbaUpcomingProps(get, schedule, now) : null;
    const quotes = fullQuotes ?? props?.rows ?? [];
    const playerRows = [];
    for (const row of quotes) {
      const game = gameById.get(String(row.eventId)), dir = row.side;
      if (!game || !row.athleteId || !row.stat || !row.book || (book && bookLabel(row.book) !== book) || !['over','under'].includes(dir) || row.hold
          || !isNum(row.line) || !isNum(row.projection?.value) || !validOdds(row[dir])
          || Date.parse(game.kickoff) !== Date.parse(row.kickoff) || !upcoming(game.kickoff, row.sourceAt)
          || !matches(row.name,row.teamName,row.teamAbbr,row.statName,title(game),league)) continue;
      const gap = row.projection.value-row.line;
      playerRows.push({ name:row.name, kickoff:row.kickoff, market:row.statName || row.stat, model:C.fixed(row.projection.value), line:row.line,
        price:`${dir==='under' ? 'U' : 'O'} ${oddsText(row[dir])}`, book:row.book, observedAt:row.sourceAt,
        gap:Math.abs(gap), difference:`${gap>0 ? '+' : ''}${C.fixed(gap)}`, liked:row.favorite === true && (!day || !nbaLineupsPending(game)
          && Date.parse(row.availabilityReportedAt) <= now && now - Date.parse(row.availabilityReportedAt) <= 3600000), history:C.nbaPropHistory(row, dir),
        href:C.playerLineHref({league,athleteId:row.athleteId,stat:row.stat,line:row.line,direction:dir,book:bookLabel(row.book),gameId:game.id}) });
    }
    const list = rows => rows.length ? `<ul class="edge-comparisons">${rows.map(r => `<li><a class="edge-comparison${r.liked ? ' is-lean' : ''}" href="${esc(r.href)}">
      <span><b>${esc(r.name)}</b><small>${esc(r.market)}</small></span>
      <span><small>Kook’n</small><b>${esc(r.model)}</b></span>
      <span><small>Book · ${esc(bookLabel(r.book))}</small><b>${esc(r.line)} · ${esc(r.price)}</b><small>Checked ${esc(ago(r.observedAt))}</small></span>
      <span><small>Projection gap</small><b>${esc(r.difference)}</b>${r.history ? `<small>History · ${esc(r.history)}</small>` : ''}</span></a></li>`).join('')}</ul>` : '';
    const group = (heading, rows) => {
      if (!rows.length) return '';
      const shown = preview ? 3 : limit;
      return `<h3>${heading} · ${rows.length}</h3>${list(rows.slice(0,shown))}${rows.length > shown ? preview
        ? `<p><a href="#edges?sport=${league}&amp;type=${heading === 'Player props' ? 'props' : 'games'}${q ? `&amp;q=${esc(encodeURIComponent(q))}` : ''}">View all ${rows.length} ${heading.toLowerCase()} ›</a></p>`
        : `<p><button class="btn small" type="button" data-more-rows>Show ${Math.min(40, rows.length-shown)} more ${heading.toLowerCase()}</button></p>` : ''}`;
    };
    if (byTime) [...comparisons, ...playerRows].forEach(row => { row.liked = false; });
    const order = (a, b) => byTime ? Date.parse(a.kickoff) - Date.parse(b.kickoff) || String(a.name).localeCompare(String(b.name)) : 0;
    const matchups = group('Matchup lines', comparisons.sort((a,b) => order(a, b) || b.gap-a.gap));
    const players = group('Player props', playerRows.sort((a,b) => order(a, b) || Number(b.liked)-Number(a.liked) || b.gap-a.gap));
    const missing = type !== 'games' && !players ? league === 'CBB' ? 'CBB player prices are unavailable.' : 'No verified NBA player prices and projections match this view.' : '';
    return section(league === 'NBA' ? 'NBA' : 'College Hoops', `${modelRecord(league, { [league.toLowerCase()]: schedule }, { byTime })}${matchups}${players}
      ${!matchups && type !== 'props' ? '<p class="small muted">No fresh matchup comparisons match this view.</p>' : ''}
      ${missing ? `<p class="small muted">${missing} <a href="#research/players?sport=${league}">Browse player charts ›</a></p>` : ''}
      ${(!schedule || league === 'NBA' && type !== 'games' && !props) ? '<p class="small muted">Some comparison data is unavailable. Refresh to retry.</p>' : ''}`,
      '', 'Research · projection gaps in stat units.');
  };
  /* Team scoring, recorded games only. Everything else about an NBA slate lives on Today, Games and the player board. */
  views.nbaTrends = async () => {
    const data = await get('app/nba.json');
    const days = (data.games || []).filter(g => Date.parse(g.kickoff) > Date.now() || C.dayOf(g.kickoff) === etDay()).map(g => C.dayOf(g.kickoff)).sort();
    const teams = new Set((data.games || []).filter(g => C.dayOf(g.kickoff) === days[0]).flatMap(g => Object.values(g.teams).map(t => String(t.id))));
    const rows = (data.teamTrends || []).filter(r => !teams.size || teams.has(String(r.team.id)));
    return `<section class="kt-page-sec"><h2>Team scoring</h2>${rows.map(r => `<article class="card" style="margin-top:12px"><p class="eyebrow">${esc(r.window)} · ${esc(r.season-1)}–${esc(String(r.season).slice(-2))}</p><h3>${teamMark(r.team,'sm','NBA')} ${esc(r.team.name || r.team.displayName || r.team.abbreviation)}</h3><p>${esc(r.points)} scored · ${esc(r.allowed)} allowed per game</p><p class="small muted">Last ${esc(r.games)} recorded games, ${esc(whenShort(r.first))} through ${esc(whenShort(r.last))}.</p></article>`).join('') || '<p class="small muted">Team scoring shows up once the next slate is set.</p>'}</section>`;
  };
  return views;
});
