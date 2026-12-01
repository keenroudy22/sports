'use strict';
/* Lazily loaded Games pages: the slate (with the college navigator), live scores, finals, the game page and the team page.
   app.js supplies the shared, already-tested view helpers; this bundle stays out of the first-load shell. */
(function (root, factory) {
  root.KRGames = factory;
})(typeof globalThis !== 'undefined' ? globalThis : this, function (ctx) {
  const { C, L, state, esc, head, section, empty, seg, segLinks, FOOTBALL, LEAGUE_NAME, teamDirectory,
    maybe, get, indexGames, withLive, defenseRows, projCard, teamMark, headshot, whenShort, dayLabel,
    bookLabel, ago, oddsText, isNum, inLeague, setLeague, liveStamp, liveFor, LIVE, favSpread, quoteAge,
    ticket, ticketButton, etDay, lineData, niceTitle, favoritePath, pctText, modelRecord, allPicks } = ctx;
  const views = {};
  /* Navigator, "why" and badge styles arrive with this bundle, so the first-load shell stays inside its budget. */
  const GAMES_CSS = ".kt-worth-strip { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(196px, 1fr); gap: 10px; margin: 10px 0 6px; padding-bottom: 6px; }\n.kt-worth-card { display: grid; gap: 4px; align-content: start; padding: 10px 12px; background: var(--felt); border: 1px solid var(--line); border-radius: var(--radius); color: var(--chalk); min-width: 0; }\n.kt-worth-card:hover { text-decoration: none; border-color: var(--line-strong); }\n.kt-worth-card .wc-t { font: 700 15px/1.1 var(--font-display); letter-spacing: .03em; text-transform: uppercase; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }\n.kt-worth-card b { font: 500 14px/1.3 var(--font-body); color: var(--kookd); }\n.kt-worth-card small { font-size: 13px; color: var(--dim); }\n"
    + ".nav-bar { display: flex; flex-wrap: wrap; gap: 8px 10px; align-items: center; margin: 0 0 12px; }\n.nav-bar .select { min-height: 38px; padding: 6px 10px; }\n"
    + ".today-game-list { display:grid; gap:8px; margin-top:10px; }\n.today-game-row { position:relative; display:grid; grid-template-columns:minmax(0,1fr) auto 16px; align-items:center; gap:10px; min-height:82px; padding:10px 12px; border:1px solid var(--line); border-radius:13px; background:linear-gradient(135deg,rgba(20,43,30,.95),rgba(8,22,15,.98)); color:var(--chalk); }\n.today-game-row:hover { border-color:var(--line-strong); text-decoration:none; }\n.today-game-row.is-live { border-color:rgba(32,199,116,.55); }\n.today-game-matchup { display:grid; grid-template-columns:minmax(0,1fr) 18px minmax(0,1fr); align-items:center; gap:5px; min-width:0; }\n.today-game-team { display:flex; align-items:center; gap:7px; min-width:0; }\n.today-game-team > span:last-child { display:grid; min-width:0; }\n.today-game-team b { overflow:hidden; font-size:14px; line-height:1.15; text-overflow:ellipsis; white-space:nowrap; }\n.today-game-team small { margin-top:2px; color:var(--dim); font-size:12px; }\n.today-game-at { color:var(--dim); font:700 12px/1 var(--font-display); text-align:center; text-transform:uppercase; }\n.today-game-read { display:grid; justify-items:end; min-width:98px; text-align:right; }\n.today-game-read small { color:var(--dim); font-size:12px; line-height:1.2; }\n.today-game-read b { margin-top:3px; font:700 21px/1 var(--font-display); }\n.today-game-read > span { margin-top:3px; color:var(--dim); font-size:12px; line-height:1.2; }\n.today-game-arrow { color:var(--kookd); font-size:24px; }\n@media(max-width:420px){.today-game-row{grid-template-columns:minmax(0,1fr) auto 12px;gap:6px;padding:9px}.today-game-matchup{grid-template-columns:minmax(0,1fr);gap:4px}.today-game-at{display:none}.today-game-team .tm{width:25px;height:25px}.today-game-team b{font-size:13px}.today-game-team small{display:none}.today-game-read{min-width:88px}}\n"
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
    if (g.cbbSource) return cbbGameCard(g.cbbSource);
    if (g.nbaSource) return nbaGameCard(g.nbaSource);
    const { badge, extra } = C.matchupCardExtras(g, { quoteAge, favSpread });
    const market = g.market || {};
    const forecastAt = g.v2?.publishedAt;
    const modelAge = forecastAt ? `<p class="small muted">Projection · ${esc(whenShort(forecastAt))}</p>` : '';
    const priceAge = market.retrievedAt ? quoteAge(market.retrievedAt, g.kickoff, Date.now(), { odds: -110, state: 'open' }) : null;
    const currentPrice = priceAge && ['fresh', 'aging'].includes(priceAge.kind);
    const checked = market.retrievedAt ? `<p class="small ${currentPrice ? 'muted' : 'caution'}">${currentPrice ? '' : 'Reference price · '}${esc(bookLabel(market.book) || 'Book')} · checked ${esc(ago(market.retrievedAt))}</p>` : '';
    return projCard(g, { ...opts, badge, extra: checked + modelAge + (extra ? `<details class="more-box"><summary>Matchup notes</summary>${extra}</details>` : '') });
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
  const cbbGameCard = (g, link = true) => {
    const name=t=>t.shortName || t.name || t.abbreviation;
    const season=y=>Number.isInteger(y) ? `${y-1}–${String(y).slice(-2)}` : '';
    const stat=s=>!s || !s.games ? 'No recorded games' : `${esc(s.wins)}–${esc(s.losses)} · ${esc(s.ppg)} scored / ${esc(s.allowed)} allowed · ${esc(s.games)} games`;
    const p=g.projection,h=g.teams.home,a=g.teams.away;
    const stats=['away','home'].map(side=>{const t=g.teams[side],s=(g.stats || {})[side] || {},c=s.current || {},prior=s.prior || {};return `<div><b>${esc(name(t))}</b><p class="small">This season · ${esc(season(c.season))}: ${stat(c)}</p><p class="small muted">Prior season · ${esc(season(prior.season))}: ${stat(prior)}</p></div>`;}).join('');
    const quote = g.firstTotal;
    const home = h.abbreviation || name(h), away = a.abbreviation || name(a);
    const margin = isNum(p.margin) ? p.margin : isNum(p.home) && isNum(p.away) ? p.home - p.away : null;
    const book = freshCbbSpread(g);
    const bookSpread = book ? C.modelSpread(home, away, -book.homeLine) : 'Unavailable';
    const spreadGap = book && margin != null ? margin + book.homeLine : null;
    const spreadDifference = spreadGap == null ? '—' : Math.abs(spreadGap) < .05 ? 'Same number'
      : `${C.fixed(Math.abs(spreadGap), 1)} toward ${spreadGap > 0 ? home : away}`;
    const difference = isNum(p.total) && isNum(quote?.line) ? C.fixed(p.total - quote.line, 1) : null;
    const first = `<div class="pc-lines nba-comparison"><span class="h"></span><span class="h">Kook’n</span><span class="h">Book</span><span class="h">Difference</span>
      <span class="k">Spread</span><span>${esc(C.modelSpread(home, away, margin))}</span><span>${esc(bookSpread)}</span><span>${esc(spreadDifference)}</span>
      <span class="k">Total</span><span>${esc(C.fixed(p.total, 1))}</span><span>${quote ? esc(quote.line) : 'Unavailable'}</span><span>${difference === null ? '—' : esc(difference)}</span></div>
      ${book ? `<p class="small muted">Spread · ${esc(book.book)} via ESPN · checked ${esc(whenShort(book.observedAt))}<br>${esc(C.spreadText(home, book.homeLine))} (${esc(oddsText(book.homeOdds))}) · ${esc(C.spreadText(away, book.awayLine))} (${esc(oddsText(book.awayOdds))})</p>` : ''}
      ${quote ? `<p class="small muted">First recorded total · ${esc(quote.book)} · ${esc(whenShort(quote.capturedAt))}. Historical quote, not a live offer.</p>` : ''}`;
    const team=t=>({id:t.id,name:name(t),abbr:t.abbreviation || name(t),logo:t.logo});
    return projCard({id:g.id,league:'CBB',kickoff:g.kickoff,neutral:p.neutral,state:'pre',home:team(h),away:team(a),v2:{home:p.home,away:p.away,total:p.total,sparse:p.sparse,winProb:p.winProb}}, {link,ranks:false,barLabel:'Baseline model win chance',extra:`${first}<details class="more-box"><summary>Team stats & model context</summary><p class="small muted">${p.neutral ? 'Neutral court' : 'Home court included'} · Not roster/injury adjusted</p>${stats}</details>`});
  };
  const cbbSlateRow = game => {
    const {away, home} = game.teams;
    const abbr = team => team.abbreviation || team.shortName || team.name;
    const name = team => team.shortName || team.name || abbr(team);
    const margin = game.projection?.margin ?? (isNum(game.projection?.home) && isNum(game.projection?.away)
      ? game.projection.home - game.projection.away : null);
    const spread = number => C.modelSpread(abbr(home), abbr(away), number);
    const quote = freshCbbSpread(game);
    const bookSpread = quote ? spread(-quote.homeLine) : 'Unavailable';
    const favoriteOdds = quote && (quote.homeLine < 0 ? quote.homeOdds : quote.awayLine < 0 ? quote.awayOdds : null);
    const total = isNum(game.projection?.total) ? C.fixed(game.projection.total, 1) : '—';
    return `<li><a class="cbb-slate-row" href="#game/${esc(game.id)}">
      <span class="cbb-slate-matchup"><b>${esc(name(away))} at ${esc(name(home))}</b><small>${esc(whenShort(game.kickoff))}</small></span>
      <span><small>Kook’n spread</small><b>${esc(spread(margin))}</b></span>
      <span><small>Book spread</small><b>${esc(bookSpread)}${isNum(favoriteOdds) ? ` · ${esc(oddsText(favoriteOdds))}` : ''}</b>${quote ? `<small>${esc(bookLabel(quote.book))}</small>` : ''}</span>
      <span><small>Kook’n total</small><b>${esc(total)}</b></span></a></li>`;
  };
  const BBALL_PRIMARY = [['pts','PTS'],['reb','REB'],['ast','AST']];
  const BBALL_EXTRA = [['fg3m','3PM'],['pra','PRA'],['pa','P+A'],['pr','P+R'],['ra','R+A']];
  const basketballStat = row => row.stat || ({points:'pts',rebounds:'reb',assists:'ast',threes:'fg3m'}[String(row.statName || '').toLowerCase()]);
  const isBasketballTeam = (row, team) => {
    if (row.team && team.id) return String(row.team) === String(team.id);
    return (row.teamAbbr && team.abbreviation && row.teamAbbr.toLowerCase() === team.abbreviation.toLowerCase())
      || (row.teamName && team.name && row.teamName.toLowerCase() === team.name.toLowerCase());
  };
  const basketballStatus = rows => {
    const holds = rows.map(row => row.hold).filter(Boolean);
    const availability = holds.map(text => /^Availability:\s*(.+)/i.exec(text)).find(Boolean);
    if (availability) return { word: availability[1], warn: !/^(available|active)$/i.test(availability[1].trim()) };
    if (holds.some(text => /report not submitted/i.test(text))) return { word: 'Report pending', warn: true };
    if (holds.some(text => /identity needs verification/i.test(text))) return { word: 'Status unverified', warn: true };
    if (holds.some(text => /role|minutes/i.test(text))) return { word: 'Role review', warn: true };
    if (rows.some(C.basketballAvailabilityHold)) return { word: 'Status unverified', warn: true };
    return rows.some(row => row.availabilityReportedAt) ? { word: 'Status checked', warn: false } : null;
  };
  const basketballMatchupProps = (league, game, picks, index, props) => {
    const gameRows = (props?.rows || []).filter(row => String(row.eventId) === String(game.providerId || String(game.id).replace(/^(?:NBA|CBB)-/, '')));
    const now = Date.now(), tip = Date.parse(game.kickoff);
    const pregame = (!game.status || game.status === 'scheduled') && tip > now;
    const posted = picks.filter(play => play.league === league && play.gameId === game.id
      && play.posted === true && !play.result && play.athleteId);
    const officialQuote = (row, stat) => row && posted.find(play => String(play.athleteId) === String(row.athleteId)
      && (play.stat || play.market) === stat && play.line === row.line && bookLabel(play.book) === bookLabel(row.book)
      && ['over', 'under'].includes(play.direction) && isNum(play.odds) && play.odds === row[play.direction]);
    const isFresh = row => {
      const age = now - Date.parse(row?.sourceAt);
      return pregame && age >= 0 && age <= 4 * 3600000;
    };
    const isLean = row => Boolean(row?.favorite && !row.hold && isFresh(row));
    const matchupDay = Number.isFinite(tip) ? C.dayOf(game.kickoff) : '';
    const recentBoxCutoff = Number.isFinite(tip) ? new Date(tip - 30 * 86400000).toISOString().slice(0, 10) : '';
    const teams = ['away','home'].map(side => game.teams[side]);
    const teamPlayers = team => {
      const members = new Map();
      for (const entry of index.players || []) if (String(entry[3]) === String(team.id)) members.set(String(entry[0]), { id:String(entry[0]), name:entry[1], pos:entry[2], entry, stats:new Map() });
      for (const row of gameRows) {
        if (!isBasketballTeam(row, team)) continue;
        const key = String(row.athleteId || row.name);
        const player = members.get(key) || { id:row.athleteId || null, name:row.name, pos:null, entry:null, stats:new Map() };
        const stat = basketballStat(row);
        const previous = player.stats.get(stat);
        if (stat && (!previous || (!officialQuote(previous, stat) && officialQuote(row, stat)))) {
          player.stats.set(stat, row);
        }
        members.set(key, player);
      }
      const priority = player => [...player.stats.entries()].reduce((score,[stat,row]) => score + (officialQuote(row, stat) ? 100 : 0) + (isLean(row) ? 50 : 0) + (isNum(row.line) ? 20 : 0), 0);
      return [...members.values()].filter(player => player.stats.size || player.entry?.[7]?.values
        || (recentBoxCutoff && player.entry?.[5] >= recentBoxCutoff && player.entry?.[5] <= matchupDay))
        .sort((a,b) => priority(b)-priority(a) || Number(Boolean(b.stats.size))-Number(Boolean(a.stats.size))
          || Number(b.entry?.[7]?.minutes || 0)-Number(a.entry?.[7]?.minutes || 0)
          || String(b.entry?.[5] || '').localeCompare(String(a.entry?.[5] || '')) || String(a.name).localeCompare(String(b.name)));
    };
    const playerLine = (player, stat) => {
      const row = player.stats.get(stat), summary = player.entry?.[7] || null;
      const held = !pregame || Boolean(row?.hold) || [...player.stats.values()].some(C.basketballAvailabilityHold);
      const projection = held ? null : row ? row.projection?.value : summary?.values?.[stat];
      const line = isNum(row?.line) ? Number(row.line) : null;
      const official = officialQuote(row, stat);
      const direction = (official?.direction || row?.side) === 'under' ? 'under' : 'over';
      const href = player.id ? esc(C.playerLineHref({ league, athleteId: player.id, stat, line, direction, book: bookLabel(row?.book), gameId: game.id })) : '';
      const gap = isNum(projection) && line != null ? projection-line : null;
      const range = !held && isNum(row?.projection?.low) && isNum(row?.projection?.high) ? `${C.fixed(row.projection.low)}–${C.fixed(row.projection.high)}` : null;
      const recent = isNum(summary?.recent?.[stat]) ? `L5 avg ${C.fixed(summary.recent[stat])}` : row?.last5?.games && (row.side || 'over') === direction ? `L5 ${row.last5.hits}/${row.last5.games} ${direction}` : null;
      const price = line == null ? '' : [isNum(row.over) || isNum(row.under) ? `O ${isNum(row.over) ? oddsText(row.over) : '—'} / U ${isNum(row.under) ? oddsText(row.under) : '—'}` : '', row.book ? bookLabel(row.book) : ''].filter(Boolean).join(' · ');
      const liked = !official && !held && isLean(row);
      const body = `<span class="prop-vs"><span><span class="prop-vs-label">${line != null && !isFresh(row) ? 'Earlier line' : 'Book'}</span><b${line == null ? ' aria-label="Book line unavailable"' : ''}>${line == null ? '—' : esc(line)}</b></span><span class="prop-vs-mark">vs</span><span><span class="prop-vs-label">Kook’n</span><b>${isNum(projection) ? esc(C.fixed(projection)) : 'Held'}</b></span></span>${gap == null ? '' : `<span class="prop-gap">Projection gap <b>${gap > 0 ? '+' : ''}${esc(C.fixed(gap))}</b></span>`}${price ? `<span class="prop-price">${esc(price)}</span>` : ''}${range ? `<span class="prop-range">Kook’n range ${esc(range)}</span>` : ''}${recent ? `<span class="prop-recent">${esc(recent)}</span>` : ''}${row?.sourceAt ? `<span class="prop-checked">${isFresh(row) ? 'Checked' : 'Earlier quote · checked'} ${esc(ago(row.sourceAt))}</span>` : ''}${official ? '<span class="pick-tag">Official pick</span>' : ''}`;
      return href ? `<a class="prop-cell${liked ? ' liked' : ''}${official ? ' official' : ''}" href="${href}">${body}</a>` : `<span class="prop-cell">${body}</span>`;
    };
    const table = (players, stats) => `<div class="table-wrap"><table class="t prop-compare"><thead><tr><th>Player · role</th>${stats.map(([,label]) => `<th>${esc(label)}</th>`).join('')}</tr></thead><tbody>${players.map(player => {
      const rows = [...player.stats.values()], status = basketballStatus(rows), role = rows.find(row => row.currentRole)?.currentRole, summary = player.entry?.[7];
      const projectedMinutes = !pregame || rows.some(C.basketballAvailabilityHold) ? null
        : rows.find(row => !row.hold && isNum(row.projection?.minutes))?.projection?.minutes ?? summary?.minutes;
      const minuteList = role?.minutes?.length ? role.minutes : summary?.recentMinutes || player.entry?.[8] || [];
      return `<tr><th class="prop-player"><span class="prop-player-head"><a href="${player.id ? `#player/${league}/${esc(player.id)}?stat=pts` : '#research/players'}">${esc(player.name)}</a><span class="prop-pos">${esc(player.pos || 'Position unavailable')}</span>${status ? `<span class="badge ${status.warn ? 'warn' : 'research'}">${esc(status.word)}</span>` : ''}</span><span class="prop-min"><b>${isNum(projectedMinutes) ? `Kook’n minutes ${esc(C.fixed(projectedMinutes))}` : 'Minutes projection held'}</b>${minuteList.length ? `<span>Recent ${minuteList.slice(-3).map(value => esc(C.fixed(value,0))).join(' · ')}</span>` : ''}</span></th>${stats.map(([stat,label]) => `<td data-stat="${esc(label)}">${playerLine(player,stat)}</td>`).join('')}</tr>`;
    }).join('')}</tbody></table></div>`;
    const blocks = teams.map(team => {
      const players = teamPlayers(team);
      const featured = players.slice(0,5), depth = players.slice(5);
      const extraPlayers = players.filter(player => BBALL_EXTRA.some(([stat]) => player.stats.has(stat) || isNum(player.entry?.[7]?.values?.[stat])));
      return `<details class="more-box prop-team" open><summary>${teamMark(team,'sm',league)} ${esc(team.name || team.abbreviation)} · ${players.length} players</summary>${players.length ? `<p class="prop-team-note">Priced lines, research leans and highest-minute roles first.</p>${table(featured,BBALL_PRIMARY)}${depth.length ? `<details class="more-box prop-depth-more"><summary>Show ${depth.length} more ${esc(team.abbreviation || '')} player${depth.length === 1 ? '' : 's'}</summary>${table(depth,BBALL_PRIMARY)}</details>` : ''}` : '<p class="small muted">No recent player logs, projections or prices are available for this team.</p>'}${extraPlayers.length ? `<details class="more-box prop-market-more"><summary>Threes & combo markets</summary>${table(extraPlayers,BBALL_EXTRA)}</details>` : ''}</details>`;
    }).join('');
    const checked = gameRows.map(row => row.sourceAt).filter(Boolean).sort().pop();
    return section('Player props & projections', `<p class="small"><b>Book line vs Kook’n projection.</b> Tap a stat to open its recent-game chart at that exact line.</p><div class="prop-legend"><span>Gap = Kook’n minus the book · our number is research, not a pick</span></div><div class="prop-teams">${blocks}</div>`, '', `${league === 'NBA' ? 'A dash under Book means no captured line.' : 'Official box scores power the CBB baseline. A dash under Book means no captured line.'} ${checked ? `Latest price check ${esc(ago(checked))}.` : 'No verified player price is stored for this matchup.'}`);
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
    catch (_) { return head('College basketball', 'CBB projections & stats', 'Research, not picks.') + (opts.gamesPage ? gameTabs('upcoming') : '') + '<p>CBB research could not be loaded. Please try again.</p>'; }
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
    return head('College basketball', 'CBB projections & stats', `${rows.length} game${rows.length === 1 ? '' : 's'} · ${projected.length} projected · ${availableCount} with a fresh spread`)
      + `${opts.gamesPage ? gameTabs('upcoming') : views.cbbPicks(data, true)}
        ${tools}
        ${!data.scheduleFresh ? '<p>Schedule update needed. Projections are held.</p>' : ''}
        ${window.html}
        ${rows.length ? `<ul class="cbb-slate" aria-label="College basketball matchups">${shown.map(cbbSlateRow).join('')}</ul>` : '<p>No upcoming games match this view.</p>'}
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
  const readerHold = text => /official .*report.*(older|stale|missing)|report is older/i.test(String(text)) ? 'Waiting on the next official injury report' : String(text);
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

  const favoriteLine = (game, league, prices, picks, now) => {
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
    const options = football ? footballFavorites(current) : basketballFavorites(game, league, now);
    /* Our number's side, shown beside the book's line. Not ranked: the model has not beaten the closing line
       (modelRecord), so only posted plays carry a rank (owner, Nov 30: real, accurate data). */
    const best = options.sort((a, b) => b.score - a.score || b.odds - a.odds || a.title.localeCompare(b.title))[0];
    if (best) return { ...best, status: 'Our number’s side · not a pick', compare: true };
    if (league === 'NBA' && ![game.spreadQuote, game.totalQuote].some(row => row && boardPrice({
      book: row.book, odds: row.homeOdds ?? row.home ?? row.over, observedAt: row.observedAt || row.retrievedAt,
    }, game.kickoff, now))) return noPrice();
    return { status: 'Pass' };
  };

  const footballReview = (rows, games, league, day, now, book, note = '') => {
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
    const tabs = `<div class="chip-scroll">${segLinks([
      [favoritePath(selected, route.day, true, selectedBook[0]), 'All model reviews', 'review'],
      [favoritePath(selected, route.day, false), 'Matchup favorites', 'favorites'],
    ], review ? 'review' : 'favorites')}</div>`;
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
          if (FOOTBALL.includes(league)) return footballReview((league === 'NFL' ? nflPrices : cfbPrices)?.lines || [], today?.games || [], league, day, now, book, modelRecord(league, { today }));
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
      const ranked = games.map(game => ({ game, line: favoriteLine(game, league, byPrice.get(game.id) || [], byPick.get(game.id) || [], now) }))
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
    .gb-stat.good { border-color:var(--line-strong); background:var(--kookd-soft); }
    .gb-stat.good b { color:var(--kookd); }
    .gb-note { margin:2px 0 12px; color:var(--dim); font-size:13px; }
    .gb-spot { display:flex; gap:8px; overflow-x:auto; padding:2px 0 8px; margin:4px 0 10px; }
    .gb-spot a { flex:0 0 auto; display:grid; gap:2px; padding:8px 12px; border:1px solid var(--line); border-radius:12px; background:var(--felt); color:var(--chalk); font-size:13px; }
    .gb-spot a b { font:700 15px/1.1 var(--font-display); letter-spacing:.03em; }
    .gb-spot a.up { border-color:rgba(242,65,78,.55); } .gb-spot a.on { border-color:var(--kookd); }
    .gb-spot a:hover { text-decoration:none; background:var(--felt-high); }
    .gb-grid { display:grid; gap:12px; grid-template-columns:repeat(auto-fill, minmax(min(100%, 340px), 1fr)); }
    .gb-card { position:relative; display:grid; gap:10px; min-width:0; padding:12px 13px 11px; border:1px solid var(--line); border-radius:16px;
      background:linear-gradient(160deg, rgba(27,59,39,.9), rgba(9,24,17,.98)); }
    .gb-card.is-up { border-color:rgba(242,65,78,.5); }
    .gb-card.is-on { border-color:var(--kookd); box-shadow:0 0 0 1px rgba(32,199,116,.25) inset; }
    .gb-top { display:flex; justify-content:space-between; gap:8px; align-items:center; color:var(--dim); font-size:12px; letter-spacing:.06em; text-transform:uppercase; }
    .gb-top:hover { text-decoration:none; color:var(--chalk); }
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
    .gb-bar span { display:block; height:100%; background:#3D5447; } .gb-bar span.pick { background:var(--kookd); }
    .gb-meter p { display:flex; justify-content:space-between; gap:8px; margin:0; font-size:12px; color:var(--dim); }
    .gb-meter p b { color:var(--chalk); }
    .gb-lines { display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:6px; }
    .gb-line { display:grid; gap:2px; align-content:start; min-width:0; padding:7px 8px; border:1px solid var(--line); border-radius:11px; background:rgba(7,18,13,.55); }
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
      return { id: s.id, league: 'CBB', kickoff: s.kickoff,
        home: boardTeam(s.teams.home, winLoss(st.home?.current)), away: boardTeam(s.teams.away, winLoss(st.away?.current)),
        proj: { home: p.home, away: p.away, margin: marginOf(p), total: p.total, winProb: chanceOf(p.winProb) },
        spread: q && isNum(q.homeLine) ? { home: q.homeLine, homeOdds: q.homeOdds, awayOdds: q.awayOdds, book: q.book, at: q.observedAt } : null,
        total: t && isNum(t.line) ? { line: t.line, book: t.book, at: t.capturedAt, opened: true } : null, ml: null };
    }
    const v = g.v2, m = g.market || {};
    if (!v || marginOf(v) == null) return null;
    return { id: g.id, league: g.league, kickoff: g.kickoff, live: g.state === 'in', home: boardTeam(g.home), away: boardTeam(g.away),
      proj: { home: v.home, away: v.away, margin: marginOf(v), total: v.total, winProb: chanceOf(v.winProb) },
      spread: isNum(m.spread) ? { home: m.spread, book: m.displayBook || m.book, at: m.retrievedAt, first: isNum(m.spreadOpen) && m.spreadOpen !== m.spread ? m.spreadOpen : null } : null,
      total: isNum(m.total) ? { line: m.total, over: m.overOdds, under: m.underOdds, book: m.displayBook || m.book, at: m.retrievedAt, first: isNum(m.totalOpen) && m.totalOpen !== m.total ? m.totalOpen : null } : null,
      ml: isNum(m.homeML) && isNum(m.awayML) ? { home: m.homeML, away: m.awayML, book: m.displayBook || m.book, at: m.retrievedAt } : null, opened: true };
  };
  /* The reads. The winner pick is the side of the projected margin; an upset call is a pick against the market's
     favorite (fair moneyline, or the spread when there is no moneyline). Leans need a point of daylight on the spread
     and a point and a half on the total; smaller gaps say "close to Vegas". */
  const HELD_MINUTES = 25;
  const boardReads = (b, now = Date.now()) => {
    const p = b.proj, sp = current(b.spread, b.kickoff, now) ? b.spread : null, tt = current(b.total, b.kickoff, now) ? b.total : null;
    const pick = isNum(p.margin) && p.margin !== 0 ? (p.margin > 0 ? 'home' : 'away') : null;
    const chance = pick && isNum(p.winProb) ? (pick === 'home' ? p.winProb : 1 - p.winProb) : null;
    const vegasHome = current(b.ml, b.kickoff, now) ? fairHome(b.ml.home, b.ml.away) : null;
    const vegasFav = vegasHome != null && Math.abs(vegasHome - .5) > .001 ? (vegasHome > .5 ? 'home' : 'away')
      : sp && sp.home ? (sp.home < 0 ? 'home' : 'away') : null;
    const spreadDiff = sp && isNum(p.margin) ? p.margin + sp.home : null;
    const totalDiff = tt && isNum(p.total) ? p.total - tt.line : null;
    /* Owner, Dec 1 ("whats your favorite picks here"): the NBA score model is a baseline that does not adjust for
       injuries, so a game missing a 25-minute player gets no lean and no upset call, and the pick is only
       highlighted where Vegas agrees. The market already knows who is out; our number does not. */
    const held = Object.values(b.out || {}).flat().filter(o => isNum(o.minutes) && o.minutes >= HELD_MINUTES)
      .sort((x, y) => y.minutes - x.minutes)[0] || null;
    if (held) return { pick, chance, vegasHome, vegasFav, held, upset: false, spreadLean: null, totalLean: null,
      pickShown: Boolean(pick && (!vegasFav || vegasFav === pick)) };
    return { pick, chance, vegasHome, vegasFav, pickShown: Boolean(pick), upset: Boolean(pick && vegasFav && pick !== vegasFav),
      spreadLean: spreadDiff != null && Math.abs(spreadDiff) >= 1 ? (spreadDiff > 0 ? 'home' : 'away') : null,
      totalLean: totalDiff != null && Math.abs(totalDiff) >= 1.5 ? (totalDiff > 0 ? 'over' : 'under') : null };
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
  const boardScore = (league, rec) => {
    if (!rec) return '';
    const tile = (label, r, good = false) => r ? `<span class="gb-stat${good ? ' good' : ''}"><small>${esc(label)}</small><b>${pctOf(r)}%</b><i>${esc(countOf(r))}</i></span>` : '';
    return `<div class="gb-score" aria-label="${esc(BOARD_NAME[league])} record">${tile('Winner picks', rec.winner, true)}${tile('Upset alerts', rec.upset)}${tile('Spread leans', rec.side)}${tile('Total leans', rec.total)}</div>
      <p class="gb-note">Our ${esc(BOARD_NAME[league])} reads, ${esc(rec.basis)}. Winner picks are the strong one. Leans (our number vs. Vegas) land about half the time, so treat them as tiebreakers. Research, not bets.</p>`;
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
  const lastName = name => { const parts = String(name || '').split(' '); return parts.length > 1 ? parts.slice(1).join(' ') : String(name || ''); };
  const boardCard = (b, posted) => {
    const r = boardReads(b), p = b.proj, H = sideName(b, 'home'), A = sideName(b, 'away');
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
    const old = r.held ? `<em class="gb-lean none">Held: ${esc(lastName(r.held.name))} out</em>` : '<em class="gb-lean none">Old line · no lean</em>';
    const leanSpread = !sp ? '' : r.held || !current(sp, b.kickoff) ? old : r.spreadLean ? `<em class="gb-lean">Lean ${esc(C.spreadText(sideName(b, r.spreadLean), r.spreadLean === 'home' ? sp.home : -sp.home))}</em>` : '<em class="gb-lean none">Close to Vegas</em>';
    const leanTotal = !tt ? '' : r.held || !current(tt, b.kickoff) ? old : r.totalLean ? `<em class="gb-lean">Lean ${r.totalLean === 'over' ? 'Over' : 'Under'}</em>` : '<em class="gb-lean none">Close to Vegas</em>';
    const lines = `<div class="gb-lines">
      <div class="gb-line"><small>Spread</small><b>${esc(bookSpread)}</b><span>Kook'n ${esc(C.modelSpread(H, A, p.margin))}</span>${leanSpread}</div>
      <div class="gb-line"><small>Total${tt?.opened && b.league === 'CBB' ? ' · opened' : ''}</small><b>${tt ? esc(tt.line) : 'No line'}</b><span>Kook'n ${isNum(p.total) ? esc(C.fixed(p.total, 1)) : '–'}</span>${leanTotal}</div>
      <div class="gb-line ml"><small>Moneyline</small>${ml ? `<b>${esc(A)} ${esc(oddsText(ml.away))}</b><span>${esc(H)} ${esc(oddsText(ml.home))}</span>` : `<b>–</b><span>${b.league === 'CBB' ? 'Spread only' : 'Not captured'}</span>`}</div></div>`;
    const outs = ['away', 'home'].map(side => { const list = outFor(side); return list.length ? `<b>${esc(sideName(b, side))}:</b> ${list.map(o => `${esc(o.name)}${o.status === 'Doubtful' ? ' (doubtful)' : ''} <span class="gb-move">${esc(o.minutes)} min</span>`).join(', ')}` : ''; }).filter(Boolean);
    const moves = [sp && isNum(sp.first) ? `spread ${esc(favSpread(H, A, sp.first))} → ${esc(favSpread(H, A, sp.home))}` : '',
      tt && isNum(tt.first) ? `total ${esc(tt.first)} → ${esc(tt.line)}` : ''].filter(Boolean);
    const moveWord = b.opened ? 'Opened' : b.firstAt ? `Since ${esc(whenShort(b.firstAt))}` : 'Moved';
    const checked = (sp || tt || ml || {}).at;
    const flags = `${r.upset ? '<span class="gb-flag up">🚨 Upset alert</span>' : ''}${on.length ? '<span class="gb-flag on">🍳 On the card</span>' : ''}`;
    return `<article class="gb-card${r.upset ? ' is-up' : ''}${on.length ? ' is-on' : ''}">
      <a class="gb-top" href="#game/${esc(b.id)}"><span>${esc(time)} · ${esc(b.league)}${b.live ? ' · live' : ''}</span><span class="gb-flags">${flags}</span></a>
      <div class="gb-teams">${team('away')}${team('home')}</div>${meter}${lines}
      ${on.length ? `<p class="gb-list gb-on">🍳 ${on.map(esc).join(' · ')}</p>` : ''}
      ${outs.length ? `<p class="gb-list gb-out"><b>OUT</b> · ${outs.join(' · ')}</p>` : ''}
      ${r.held ? `<p class="gb-list gb-move">⚠️ Leans held: ${esc(r.held.name)} is out, and our number doesn't adjust for injuries yet. Vegas already has.</p>` : ''}
      ${moves.length ? `<p class="gb-list gb-move">📈 ${moveWord}: ${moves.join(' · ')}</p>` : ''}
      <p class="gb-foot"><span>${checked ? `${esc(bookLabel((sp || tt || ml).book) || 'Book')} · ${esc(ago(checked))}` : 'No current line'}</span><a href="#game/${esc(b.id)}">Game page ›</a></p></article>`;
  };
  const gameBoard = async () => {
    const want = l => state.league === 'ALL' || state.league === l;
    const load = (league, path) => state.league === league ? get(path) : want(league) ? maybe(path) : null;
    const [today, nba, cbb, picks] = await Promise.all([want('NFL') || want('CFB') ? get('app/today.json') : null,
      load('NBA', 'app/nba.json'), load('CBB', 'app/cbb.json'), Promise.resolve().then(allPicks).catch(() => [])]);
    const now = Date.now();
    const football = withLive((today?.games || []).filter(g => FOOTBALL.includes(g.league) && want(g.league)));
    const sources = [...football.games.filter(g => !g.completed),
      ...(nba?.games || []).filter(g => g.status === 'scheduled').map(g => ({ nbaSource: g })),
      ...(cbb?.games || []).filter(g => g.projection).map(g => ({ cbbSource: g }))];
    let games = sources.map(boardGame).filter(b => b && (b.live || Date.parse(b.kickoff) > now))
      .sort((a, b) => String(a.kickoff).localeCompare(String(b.kickoff)) || String(a.id).localeCompare(String(b.id)));
    const q = state.games.q.trim().toLowerCase();
    if (q) games = games.filter(b => [b.home.abbr, b.home.name, b.home.short, b.away.abbr, b.away.name, b.away.short].some(v => String(v || '').toLowerCase().includes(q)));
    const top = `${head('Games', 'Game board', 'Projected scores, who wins, and where we lean against Vegas.')}${gameTabs('upcoming')}`;
    const onDay = d => games.filter(b => C.dayOf(b.kickoff) === d);
    const dayKeys = [...new Set(games.map(b => C.dayOf(b.kickoff)))].sort();
    const day = state.games.upDay === 'all' || dayKeys.includes(state.games.upDay) ? state.games.upDay : dayKeys[0];
    const toolbar = `<div class="toolbar">${dayKeys.length > 1 ? `<div class="chip-scroll">${seg('gup', [...dayKeys.map(d => [d, `${whenShort(onDay(d)[0].kickoff).split(',')[0]} · ${onDay(d).length}`]), ['all', `All · ${games.length}`]], day)}</div>` : ''}${teamSearch()}</div>`;
    if (!games.length) return `${top}${toolbar}${empty(q ? 'No game matches' : 'No upcoming games', q ? 'Try a team name or abbreviation.' : 'The next slate shows up here once it is scheduled.', 'games')}`;
    const list = q || day === 'all' ? games : onDay(day);
    const posted = postedByGame(picks);
    const spot = list.filter(b => posted.has(b.id) || boardReads(b).upset).slice(0, 10);
    const spotlight = spot.length ? `<div class="gb-spot" aria-label="Spotlight">${spot.map(b => { const r = boardReads(b), on = posted.has(b.id);
      return `<a class="${on ? 'on' : 'up'}" href="#game/${esc(b.id)}"><b>${on ? '🍳' : '🚨'} ${esc(sideName(b, 'away'))} at ${esc(sideName(b, 'home'))}</b><span>${on ? 'On the card' : `Upset alert: ${esc(sideName(b, r.pick))}`} · ${esc(whenShort(b.kickoff).split(', ').pop())}</span></a>`; }).join('')}</div>` : '';
    const sections = BOARD_ORDER.map(league => {
      /* Games no book has priced (small-school opponents) go last; there is nothing to bet or lean on. */
      const rows = list.filter(b => b.league === league).sort((a, b) => Number(!(a.spread || a.total || a.ml)) - Number(!(b.spread || b.total || b.ml)));
      if (!rows.length) return '';
      const limit = q ? rows.length : league === 'CBB' || league === 'CFB' ? 12 : 16;
      const first = rows.slice(0, limit), rest = rows.slice(limit);
      return `<section class="section" id="board-${league.toLowerCase()}"><div class="section-head"><h2>${esc(BOARD_NAME[league])} · ${rows.length}</h2></div>
        ${boardScore(league, boardRecords(league, { today, nba, cbb }))}
        <div class="gb-grid">${first.map(b => boardCard(b, posted)).join('')}</div>
        ${rest.length ? `<details class="more-box"><summary>All ${rows.length} ${esc(BOARD_NAME[league])} games</summary><div class="gb-grid">${rest.map(b => boardCard(b, posted)).join('')}</div></details>` : ''}</section>`;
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
      catch (_) { return `${head('NBA Games','NBA games & projections','Research, not best bets.')}${tabs}<p>NBA research could not be loaded. Please try again.</p>`; }
      const window=projectionWindow((data.games || []).filter(g => tab === 'final' ? g.status === 'final' : g.status !== 'final' && Date.parse(g.kickoff) >= Date.now()),tab==='final');
      const rows=window.rows;
      return `${head('NBA Games', tab === 'final' ? 'NBA finals' : 'NBA games & projections', 'Kook’n projections vs. sportsbook lines.')}${tabs}${window.html}${nbaProjectionContext(rows)}<div class="projs">${rows.map(g => nbaGameCard(g)).join('')}</div>${rows.length ? '' : '<p class="small muted">No matching NBA games are stored.</p>'}<p><a href="#today?sport=NBA">NBA plays, player lines & trends ›</a></p>`;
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
          <p class="game-meta" style="align-self:center;text-align:right">${live ? '<span class="live-dot"></span>' : ''}${esc(word)}${FOOTBALL.includes(league) ? `<br><a href="#game/${esc(g.id)}">Game page</a>` : g.source && /^https:\/\//.test(g.source.url || '') ? `<br><a href="${esc(g.source.url)}" target="_blank" rel="noopener">ESPN ↗</a>` : ''}</p></div>
          ${g.status === 'scheduled' && g.pregameOdds && snap && L.freshness(snap) === 'fresh' && Date.parse(g.kickoff) > Date.now() ? `<details class="more-box" data-box="pregame:${esc(g.id)}" style="margin:-4px 0 8px"><summary>Pregame lines · ${esc(g.pregameOdds.book)}</summary><div class="pill-row">${g.pregameOdds.rows.map(r => `<span class="pill">${esc(['away', 'home'].includes(r.side) ? ((g.teams || {})[r.side] || {}).abbreviation || r.side : r.side === 'over' ? 'Over' : 'Under')} ${esc(r.market)} ${r.line != null ? esc(r.market === 'Spread' ? C.signed(r.line) : r.line) + ' ' : ''}<b>${esc(oddsText(r.price))}</b></span>`).join('')}</div><p class="small muted" style="margin-top:6px">ESPN-supplied pregame quotes · checked ${esc(ago(new Date(snap.at).toISOString()))}. Book update time unavailable. Confirm in your sportsbook; these are not in-play odds or picks.</p></details>` : ''}${recent(g, league)}`;
      }).join('')}</div>`);
    }).join('');
    const none = failed === leagues.length ? empty('Score feed unavailable', 'The live scoreboard did not answer. Saved scores show when we have them. <button type="button" class="btn small" data-retry>Try again</button>', 'games')
      : empty(status === 'all' ? `No games ${day === etDay() ? 'today' : day === etDay(-1) ? 'yesterday' : 'tomorrow'}` : `No ${status} games`, 'Nothing on the schedule for this sport and filter.', 'games');
    return `${opts.day ? '' : controls}${blocks || `<div style="margin-top:14px">${none}</div>`}`;
  };

  const basketballScoreCard = (game, league) => {
    const final = game.status === 'final';
    const live = ['in_progress', 'delayed', 'suspended'].includes(game.status);
    const pastTip = Date.parse(game.kickoff) <= Date.now();
    const word = final || live || game.status && game.status !== 'scheduled'
      ? game.statusDetail || LIVE_WORD[game.status] || (final ? 'Final' : 'Live')
      : pastTip ? 'Score update pending' : game.hold || 'Team projection unavailable';
    const team = side => {
      const t = game.teams[side];
      return { ...t, abbr:t.abbreviation, score:final || live ? game.scores?.[side] ?? t.score : null };
    };
    return projCard({id:game.id, league, kickoff:game.kickoff, home:team('home'), away:team('away'),
      state:live ? 'in' : 'pre', completed:final, status:live ? word : ''}, {link:false, ranks:false})
      + `<p class="small muted">${esc(word)} · <a href="#games/live?sport=${league}">Live &amp; scores ›</a></p>`;
  };
  views.game = async route => {
    const back = '<a class="back" href="#games">← Games</a>';
    const league = /^(NBA|CBB)-/.exec(route.id)?.[1];
    if (league) {
      const matchup = await get(`app/games/${route.id}.json`).catch(() => null);
      let game, research, playerIndex, rows, picks;
      if (matchup?.game?.id === route.id && Array.isArray(matchup.players) && Array.isArray(matchup.picks)
          && Array.isArray(matchup.matchupPropEvents)) {
        ({ game, picks } = matchup);
        research = matchup.research ? game : null;
        playerIndex = matchup;
        rows = league === 'NBA' ? await C.nbaMatchupProps(get, matchup, route.id) : { rows: [] };
      } else {
        // Keep the matchup available during mixed-version deploys and for older saved links.
        const dataRequest = get(`app/${league.toLowerCase()}.json`).catch(() => null);
        const [data, index, props, records] = await Promise.all([
          dataRequest,
          get(`app/players/${league}.json`).catch(() => ({players:[]})),
          league === 'NBA' ? dataRequest.then(data => C.nbaMatchupProps(get, data, route.id)) : {rows:[]},
          league === 'NBA' ? ctx.allPicks().catch(() => []) : []]);
        research = data?.games?.find(g => g.id === route.id);
        game = research || (await maybe('sports.json'))?.leagues?.[league]?.games?.find(g => g.id === route.id);
        playerIndex = index;
        rows = props;
        picks = records;
      }
      if (!game) return head(league, 'Matchup unavailable', 'This game is outside the stored schedule.', back);
      const title = `${game.teams.away.name} at ${game.teams.home.name}`;
      const top = head(league, title, esc(whenShort(game.kickoff)), back);
      const card = research && league === 'NBA' ? nbaGameCard(research, false)
        : research?.projection ? cbbGameCard(research, false) : basketballScoreCard(game, league);
      return top + card + basketballMatchupProps(league, game, picks, playerIndex, rows);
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
  function nbaTrialSection(data, readiness = '') {
    const trial = data.trial || {};
    const plays = (trial.plays || []).slice().reverse();
    const open = plays.filter(p => !p.result);
    const past = plays.filter(p => !open.includes(p));
    const ticket = p => {
      const side = p.marketType === 'player' ? `${p.player} ${p.direction} ${p.line} ${{pts:'points',reb:'rebounds',ast:'assists'}[p.stat] || ''}` : p.marketType === 'total' ? `${p.direction} ${p.line}` : p.marketType === 'moneyline' ? `${p.teams[p.direction].abbreviation} moneyline` : `${p.teams[p.direction].abbreviation} ${C.signed(p.line)}`;
return `<article class="card" style="margin-top:12px"><h3>${p.athleteId ? `<a href="#player/NBA/${esc(p.athleteId)}${p.stat ? `?stat=${esc(p.stat)}` : ''}">${esc(p.teams.away.abbreviation)} at ${esc(p.teams.home.abbreviation)} · ${esc(side)}</a>` : `${esc(p.teams.away.abbreviation)} at ${esc(p.teams.home.abbreviation)} · ${esc(side)}`}</h3><p>${esc(oddsText(p.odds))} ${esc(bookLabel(p.book))} · ${C.stakeOf(p)}u · ${esc(whenShort(p.kickoff))}</p><p class="small">${p.result ? `${esc(p.result)}${p.actual == null ? '' : ` · final ${esc(p.actual)}`}` : 'Open in the NBA record.'}</p>${p.athleteId ? `<p><a href="#player/NBA/${esc(p.athleteId)}${p.stat ? `?stat=${esc(p.stat)}` : ''}">Last 5, Last 10 & full player chart →</a></p>` : ''}<p class="small muted">Original published price; check your book.</p><img src="${esc(p.card)}" alt="NBA ticket" loading="lazy" style="max-width:100%;height:auto"></article>`;
    };
    return `<section class="kt-page-sec" id="nba-plays"><h2>Today's plays <span class="badge">NBA picks</span></h2>${open.length ? open.map(ticket).join('') : `<p class="small">${esc(String(trial.note || 'No NBA play has been posted.').replace(/NBA Trial/g, 'NBA picks'))}</p>`}<p class="small muted">New NBA picks use 1u within the shared daily exposure limit.</p><details class="more-box"><summary>NBA record: ${esc(trial.record?.win || 0)}–${esc(trial.record?.loss || 0)} · ${esc(Number(trial.record?.units || 0).toFixed(2))}u</summary><p class="small">${esc(trial.record?.graded || 0)} graded</p>${readiness}${past.map(ticket).join('')}${(trial.seasons || []).length > 1 ? trial.seasons.map(s => `<p>${esc(s.season-1)}–${esc(String(s.season).slice(-2))} · ${s.stage === 3 ? 'Playoffs' : 'Regular season'} · ${esc(s.record.win)}–${esc(s.record.loss)} · ${esc(Number(s.record.units).toFixed(2))}u</p>`).join('') : ''}</details></section>`;
  }
  const nbaProjectionContext = games => games.some(g => g.projection?.sparse && g.status !== 'final') ? '<p class="small muted nba-history">Early-season projections draw on last season’s team ratings while this season’s results build.</p>' : '';
  const nbaGameCard = (g, link = true) => {
    // The schedule snapshot can lag tipoff. Never show a cached pregame
    // projection as if the matchup were still upcoming, or invent a live score.
    if (g.status === 'scheduled' && Date.parse(g.kickoff) <= Date.now()) {
      const team = side => `<div class="pc-team">${teamMark(g.teams[side], 'md', 'NBA')}<b>${esc(g.teams[side].name || g.teams[side].abbreviation)}</b></div>`;
      return `<div class="proj"><div class="pc-meta"><span>${esc(whenShort(g.kickoff))} · NBA</span></div><div class="pc-top">${team('away')}<div class="pc-mid"><small>Update pending</small><b class="num">–</b><span>Tip time passed</span></div>${team('home')}</div><p class="small muted">The stored schedule has not updated. <a href="#games/live?sport=NBA">Check Live & scores ›</a></p></div>`;
    }
    const fresh = q => q && g.status === 'scheduled' && Date.now() < Date.parse(g.kickoff) && Date.now()-Date.parse(q.retrievedAt) >= 0 && Date.now()-Date.parse(q.retrievedAt) <= 14400000;
    const quote = fresh(g.totalQuote) ? g.totalQuote : null, spread = fresh(g.spreadQuote) ? g.spreadQuote : null, ml = fresh(g.moneylineQuote) ? g.moneylineQuote : null;
    const p = g.projection || {}, home = g.teams.home.abbreviation, away = g.teams.away.abbreviation;
    const margin = isNum(p.margin) ? p.margin : isNum(p.home) && isNum(p.away) ? Math.round((p.home-p.away)*10)/10 : null;
    const gap = n => Math.abs(n) < .05 ? 'Same number' : `${C.fixed(Math.abs(n),1)} ${n > 0 ? 'higher' : 'lower'}`;
    const comparison = g.status !== 'scheduled' ? '' : `<div class="pc-lines nba-comparison"><span class="h"></span><span class="h">Kook’n</span><span class="h">Book</span><span class="h">Difference</span>
      <span class="k">Spread</span><span>${margin == null ? '—' : esc(C.modelSpread(home,away,margin))}</span><span>${spread ? esc(C.modelSpread(home,away,-spread.homeLine)) : 'Unavailable'}</span><span>${spread && margin != null ? Math.abs(margin+spread.homeLine) < .05 ? 'Same number' : `${esc(C.fixed(Math.abs(margin+spread.homeLine),1))} toward ${esc(margin+spread.homeLine > 0 ? home : away)}` : '—'}</span>
      <span class="k">Total</span><span>${isNum(p.total) ? esc(C.fixed(p.total,1)) : '—'}</span><span>${quote ? esc(quote.line) : 'Unavailable'}</span><span>${quote && isNum(p.total) ? esc(gap(p.total-quote.line)) : '—'}</span></div>`;
    const prices = [spread ? `${home} ${C.signed(spread.homeLine)} (${oddsText(spread.home)}) · ${away} ${C.signed(spread.awayLine)} (${oddsText(spread.away)}) · ${bookLabel(spread.book)} · ${whenShort(spread.retrievedAt)}` : '',
      quote ? `Book total ${quote.line} · over ${oddsText(quote.over)} / under ${oddsText(quote.under)} · ${bookLabel(quote.book)} · ${whenShort(quote.retrievedAt)}` : '',
      ml ? `Moneyline: ${home} ${oddsText(ml.home)} · ${away} ${oddsText(ml.away)} · ${bookLabel(ml.book)} · ${whenShort(ml.retrievedAt)}` : ''].filter(Boolean);
    const extra = comparison + (prices.length ? `<p class="pc-why small">${prices.map(esc).join('<br>')}<br>Prices seen at the times above.</p>` : '') + (g.status === 'scheduled' ? '<p class="small muted">Projection differences, not picks or win probabilities. Missing or older-than-four-hour prices are not shown.</p>' : '');
    const team = side => ({...g.teams[side], abbr:g.teams[side].abbreviation, score:g.scores?.[side]});
    // Reuse football's bar with the stored score-model probability, never a
    // probability inferred from the score ratio, prices or projection gap.
    const v2 = {...p}; delete v2.margin;
    if (g.status !== 'scheduled') delete v2.winProb;
    const roster = g.status === 'scheduled' && g.rosterContext ? `<p class="small muted">${esc(g.rosterContext.note)}${g.rosterContext.holds?.length ? ' ' + [...new Set(g.rosterContext.holds.map(readerHold))].map(esc).join(' · ') : ''}</p>` : '';
    const adjustedMargin = g.rosterContext?.adjustedMarkets?.includes('margin');
    const modelNote = isNum(v2.winProb) && v2.winProb >= 0 && v2.winProb <= 1 ? `<p class="small muted">Model win chance is a score-model estimate; ${adjustedMargin ? 'validated roster adjustment applied; not a bet.' : 'not injury-adjusted or a bet.'}</p>` : '';
    return projCard({id:g.id,league:'NBA',kickoff:g.kickoff,home:team('home'),away:team('away'),state:g.status === 'in_progress' ? 'in' : 'pre',completed:g.status === 'final',v2},{link:link !== false,ranks:false,barLabel:'Model win chance',extra:comparison + (g.status === 'scheduled' && g.rosterContext?.holds?.length ? `<p class="small muted">${esc([...new Set(g.rosterContext.holds.map(readerHold))].join(' · '))}</p>` : '') + (prices.length ? `<p class="small muted">${esc(bookLabel((spread || quote || ml).book))} · checked ${esc(ago((spread || quote || ml).retrievedAt))}</p>` : '<p class="small muted">No fresh book price.</p>') + `<details class="more-box"><summary>Prices & availability</summary>${extra.slice(comparison.length)}${roster}${modelNote}</details>`});
  };
  const nbaSummaryGame = g => {
    const p = g.projection || {}, delayed = g.status === 'scheduled' && Date.parse(g.kickoff) <= Date.now();
    const live = g.status === 'in_progress', final = g.status === 'final';
    const hasScore = (live || final) && isNum(g.scores?.away) && isNum(g.scores?.home);
    const label = delayed ? 'Update pending' : live ? 'Live' : final ? 'Final' : whenShort(g.kickoff);
    const score = delayed ? '—' : hasScore ? `${g.scores.away}–${g.scores.home}` : isNum(p.away) && isNum(p.home) ? `${C.fixed(p.away,0)}–${C.fixed(p.home,0)}` : '—';
    const freshTotal = g.totalQuote && g.status === 'scheduled' && Date.now() < Date.parse(g.kickoff) && Date.now()-Date.parse(g.totalQuote.retrievedAt) >= 0 && Date.now()-Date.parse(g.totalQuote.retrievedAt) <= 14400000;
    const note = delayed ? 'Tip time passed' : hasScore && isNum(p.away) ? `Kook’n had ${C.fixed(p.away,0)}–${C.fixed(p.home,0)}` : isNum(p.total) ? `Kook’n total ${C.fixed(p.total,1)}${freshTotal ? ` · Book ${g.totalQuote.line}` : ''}` : 'Projection pending';
    const team = side => { const t = g.teams[side]; return `<span class="today-game-team">${teamMark(t,'sm','NBA')}<span><b>${esc(t.shortName || t.name || t.displayName || t.abbreviation)}</b><small>${esc(t.abbreviation || '')}</small></span></span>`; };
    return `<a class="today-game-row${live ? ' is-live' : ''}" href="${delayed ? '#games/live?sport=NBA' : `#game/${esc(g.id)}`}"><span class="today-game-matchup">${team('away')}<span class="today-game-at">at</span>${team('home')}</span><span class="today-game-read"><small>${esc(label)}</small><b class="num">${esc(score)}</b><span>${esc(note)}</span></span><span class="today-game-arrow" aria-hidden="true">›</span></a>`;
  };
  views.nbaSummary = (data, { showPicks = true } = {}) => {
    const games = (data.games || []).filter(g => C.dayOf(g.kickoff) === etDay());
    const open = (data.trial?.plays || []).filter(p => !p.result && C.dayOf(p.kickoff) === etDay());
    if (!games.length && !open.length) return '';
    const picks = showPicks ? (open.length ? `${open.length} posted NBA pick${open.length === 1 ? '' : 's'} today. ` : 'No NBA play posted yet. ') : '';
    return `<section class="kt-sec" id="today-nba"><div class="kt-focus-head"><h2>Today’s NBA</h2><a href="#today?sport=NBA">NBA plays, props & trends ›</a></div><p class="small">${picks}${games.length} game${games.length === 1 ? '' : 's'} · tap a matchup for Kook vs Book.</p>${showPicks && open.length ? nbaTrialSection({...data,trial:{...data.trial,plays:open}}) : ''}${nbaProjectionContext(games)}${games.length ? `<div class="today-game-list">${games.slice(0,3).map(nbaSummaryGame).join('')}</div>` : ''}<a class="more" href="#today?sport=NBA">${games.length > 3 ? `See all ${games.length} NBA games` : 'Open NBA Today'} ›</a></section>`;
  };
  /* Today's every-game list: one compact row per NBA game on today's slate, in start order. */
  views.nbaGameRows = data => (data?.games || []).filter(g => C.dayOf(g.kickoff) === etDay())
    .sort((a, b) => String(a.kickoff).localeCompare(String(b.kickoff))).map(nbaSummaryGame);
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
  views.nbaToday = async (opts = {}) => {
    let data = opts.data || await get('app/nba.json');
    const matches = (...values) => !opts.q || C.researchMatches(opts.q, ...values);
    const mode = opts.mode || 'lines';
    const showGames = !opts.embedded || mode === 'lines' && opts.type !== 'props';
    const showProps = !opts.embedded || mode === 'players' || mode === 'lines' && opts.type !== 'games';
    /* Team trends stay in the research trends view; the retired team-trend cards are off NBA Today (owner, Nov 30). */
    const showTrends = Boolean(opts.embedded) && mode === 'trends';
    if (showProps && data.playerPropsFile === 'nba-props.json' && !Array.isArray(data.playerProps?.rows)) {
      try {
        const props = await get('app/nba-props.json');
        if (!Array.isArray(props.rows)) throw new Error('Missing prop rows');
        data = { ...data, playerProps: props };
      } catch (_) {
        data = { ...data, playerProps: { ...data.playerProps, rows: [], note: 'Player comparisons could not be loaded. Refresh to retry; no missing estimate is shown.' } };
      }
    }
    const todayGames = (data.games || []).filter(g => C.dayOf(g.kickoff) === etDay());
    const focusDay = todayGames.length ? etDay() : (data.games || []).filter(g => Date.parse(g.kickoff) > Date.now()).map(g => C.dayOf(g.kickoff)).sort()[0];
    const focusGames = (data.games || []).filter(g => C.dayOf(g.kickoff) === focusDay);
    const teamsToday = new Set(focusGames.flatMap(g => Object.values(g.teams).map(t => String(t.id))));
    const laterGames = (data.games || []).filter(g => C.dayOf(g.kickoff) > (focusDay || etDay()));
    const games = focusGames.filter(g => matches(...Object.values(g.teams).flatMap(t => [t.name,t.displayName,t.abbreviation]))).map(g => nbaGameCard(g)).join('');
    const trends = (data.trends || []).filter(r => matches(r.name,r.statName)).map(r => `<article class="card" style="margin-top:12px"><p class="eyebrow">${esc(r.window)} · ${esc(r.season-1)}–${esc(String(r.season).slice(-2))}</p><h3>${esc(r.name)} · ${esc(r.statName)}</h3><p>${esc(r.average)} average across ${esc(r.games)} recorded games</p><p class="small muted" style="overflow-wrap:anywhere">Game log: ${esc(r.values.join(' · '))}</p><p class="tiny muted">${esc(r.dates[0])} through ${esc(r.dates.at(-1))}. Recorded appearances only.</p></article>`).join('');
    const ready = data.readiness;
    const propAvailability = data.playerProps?.availabilityAt ? `<p class="small muted">Player availability checked ${esc(whenShort(data.playerProps.availabilityAt))}. Recheck before playing; these are research baselines.</p>` : '';
    const readiness = ready ? `<details class="more-box"><summary>NBA picks · model research</summary><p class="small muted">Saved pregame forecasts and later outcomes are tracked separately from posted picks.</p></details>` : '';
    const live = opts.embedded || opts.game ? '' : await views.gamesLive({day:etDay()});
    const playerProps = (data.playerProps?.rows || []).filter(r => (!opts.game || String(r.eventId) === String(opts.game.providerId)) && matches(r.name,r.teamName,r.statName) && (opts.game || !focusDay || C.dayOf(r.kickoff) === focusDay) && Date.now() < Date.parse(r.kickoff) && Date.now()-Date.parse(r.sourceAt) >= 0 && Date.now()-Date.parse(r.sourceAt) <= 14400000).map(r => {
      const chartHref = C.playerLineHref({league:'NBA',athleteId:r.athleteId,stat:r.stat,line:r.line,direction:r.side || 'over',book:bookLabel(r.book),gameId:r.eventId ? `NBA-${r.eventId}` : null});
      return `<article class="card" style="margin-top:12px;min-width:0;overflow-wrap:anywhere">
      <p class="eyebrow">${esc(r.teamName)} · ${esc(whenShort(r.kickoff))}${r.favorite ? ' · FAVORITE PROP · RESEARCH' : ''}</p>${String(r.photo || '').startsWith('https://a.espncdn.com/') ? `<img src="${esc(r.photo)}" alt="" loading="lazy" style="float:right;width:48px;height:48px;object-fit:cover;border-radius:50%;margin:0 0 8px 8px">` : ''}<h3><a href="${esc(chartHref)}">${esc(r.name)} · ${esc(r.statName)}</a></h3>
      <p>Book line ${esc(r.line)} · over ${esc(oddsText(r.over))} / under ${esc(oddsText(r.under))} · ${esc(bookLabel(r.book))}</p>
      ${r.currentRole?.games ? `<p class="small"><b>This season’s workload:</b> ${r.currentRole.minutes.map(m => esc(m)).join(' / ')} minutes in the last ${esc(r.currentRole.games)} recorded game${r.currentRole.games === 1 ? '' : 's'}${Number.isInteger(r.currentRole.starts) ? ` · ${esc(r.currentRole.starts)} start${r.currentRole.starts === 1 ? '' : 's'}` : ''}.</p><p class="tiny muted">${String(r.currentRole.source || '').startsWith('https://') ? `<a href="${esc(r.currentRole.source)}" target="_blank" rel="noopener">Latest game ${esc(whenShort(r.currentRole.asOf))}</a>` : esc(whenShort(r.currentRole.asOf))}. Observed workload, not tonight’s confirmed minutes.</p>` : '<p class="small muted">No current-season workload recorded yet.</p>'}
      ${(r.opportunityContext || []).filter(c => c.analysisOnly === true && c.admissionReady === false && ['passing','rebounding'].includes(c.kind) && isNum(c.season?.games) && isNum(c.recent?.games)).map(c => {
        const key = c.kind === 'passing' ? 'potentialAssists' : 'reboundChances';
        const label = c.kind === 'passing' ? 'potential assists' : 'rebound chances';
        const base = c.season.metrics?.[key], recent = c.recent.metrics?.[key];
        if (!isNum(base) || !isNum(recent)) return '';
        return `<div class="small" style="margin-top:8px"><b>Observed opportunities:</b> ${esc(recent)} ${label} per game across ${esc(c.recent.games)} recent tracked games · season ${esc(base)} across ${esc(c.season.games)} tracked games.<p class="tiny muted">Checked ${esc(whenShort(c.observedAt))}. Recent games overlap the season sample. Opportunity counts are not a projection or chance to cash.</p>${(c.warnings || []).some(w => String(w).includes('definitions/coverage')) ? '<p class="tiny muted">Assist definitions or tracking coverage differ; no conversion rate calculated.</p>' : ''}</div>`;
      }).join('')}
      ${r.roleReview ? `<div class="small" style="margin-top:8px"><b>Tonight’s role: ${esc(r.roleReview.headline)}</b><p>${esc(r.roleReview.explanation)}</p><p class="tiny muted">Reviewed ${esc(whenShort(r.roleReview.checkedAt))} · ${r.roleReview.sources.map(s => `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.label)}</a>`).join(' · ')}</p></div>` : ''}
      ${r.projection ? `<p style="margin-top:8px"><b>${r.projection.minutesBasis ? 'News-aware estimate' : 'Historical baseline'}: ${esc(r.projection.value)}</b> · ${esc(r.projection.minutes)} ${r.projection.minutesBasis === 'analyst-estimate' ? 'estimated' : r.projection.minutesBasis ? 'reported' : 'baseline'} minutes</p>
      ${r.projection.minutesBasis ? `<p class="small muted">Old baseline: ${esc(r.projection.baselineValue)} at ${esc(r.projection.baselineMinutes)} minutes. ${r.projection.minutesBasis === 'analyst-estimate' ? 'My minutes estimate, not a coach-announced limit.' : 'Minutes based on the linked report.'} The scoring/rebounding rate still comes from the history below.</p>` : '<p class="small muted">Historical minutes and production, not a confirmed workload for tonight.</p>'}
      <p class="small">${esc(r.side)} ${esc(r.line)} · my number is ${esc(Math.abs(r.gap))} ${r.gap > 0 ? 'above' : 'below'} the line.</p>
      <p class="small muted">${esc(r.projection.window)} · ${esc(r.projection.season-1)}–${esc(String(r.projection.season).slice(-2))} · ${esc(r.projection.sample)} full-role games. Historical scaled range ${esc(r.projection.low)}–${esc(r.projection.high)}, not a prediction interval.</p>
      <p class="small">Exact-line ${esc(r.side)} hits: last 5 ${esc(r.last5.hits)}/${esc(r.last5.games)} · last 10 ${esc(r.last10.hits)}/${esc(r.last10.games)} · recorded season ${esc(r.seasonHistory.hits)}/${esc(r.seasonHistory.games)}</p>
      <p class="small">${esc(r.projection.minutes)} ${r.projection.minutesBasis ? 'reviewed' : 'baseline'} minutes × ${esc(r.projection.rate)} ${esc(r.statName)} per minute from ${esc(r.projection.sample)} full-role games.</p>` : `<p class="small" style="margin-top:8px">${esc(r.hold || 'Projection unavailable')}</p>`}
      ${C.nbaTicketLines && ticketButton ? `<div class="btn-row" style="margin-top:10px">${C.nbaTicketLines([r]).filter(l => l.state === 'open').map(l => ticketButton(l.id, l.title, l.direction)).join('')}<a class="btn small" href="#ticket">Compare my ticket →</a></div><p class="tiny muted">Personal draft only; no validated NBA EV estimate.</p>` : ''}
      <p><a href="${esc(chartHref)}">Last 5, Last 10 & full player chart →</a></p><p class="tiny muted">Prices seen ${esc(whenShort(r.sourceAt))}${r.rosterAt ? ` · Roster checked ${esc(whenShort(r.rosterAt))}` : ''} · <a href="https://sharpapi.io">SharpAPI</a> / ESPN game logs</p></article>`; });
    if (opts.game) return `${nbaGameCard(opts.game, false)}<section class="section"><h2>Player projections vs lines</h2>
      ${propAvailability}${playerProps.join('') || '<p>No fresh player prices for this matchup.</p>'}</section>`;
    const trial = nbaTrialSection(data, readiness);
    const brief = data.morningBrief;
    const morning = !opts.research && !opts.embedded && brief?.league === 'NBA' && !(data.trial?.plays || []).some(p => !p.result)
      && C.dayOf(brief.kickoff) === etDay() && Date.parse(brief.kickoff) > Date.now()
      && Date.now() - Date.parse(brief.observedAt) >= 0 && Date.now() - Date.parse(brief.observedAt) <= 4 * 3600000
      ? `<section class="kt-page-sec"><h2>Strongest morning lean</h2><p class="small" style="white-space:pre-line;overflow-wrap:anywhere">${esc(brief.text)}</p><p class="tiny muted">Checked ${esc(whenShort(brief.capturedAt))}</p></section>` : '';
    return `${opts.embedded ? '<section class="kt-page-sec" id="research-nba"><h2>NBA research</h2><p class="small muted">Separate historical samples and research baselines, not ranked against football’s price-check scores.</p>' : head(opts.research ? 'NBA Research' : 'NBA Today', opts.research ? 'NBA projections, props & trends' : data.heading || 'NBA Today')}<p class="small">${focusDay === etDay() ? 'Today’s NBA' : focusDay ? `Next NBA slate · ${esc(dayLabel(focusGames[0].kickoff))}` : 'NBA'} · ${esc(focusGames.length)} game${focusGames.length === 1 ? '' : 's'}. ${opts.research ? 'Research only; posted plays are on NBA Today.' : 'Posted plays first, then matchups and player lines.'}</p>${opts.embedded ? '<p><a href="#research/lines?sport=NBA">Full NBA research ›</a></p>' : opts.research ? '<p><a href="#today?sport=NBA">NBA Today & posted plays ›</a></p>'+readiness : trial}
      ${morning}${!data.scheduleFresh ? '<p class="small muted">Schedule update unavailable. These are the last stored games.</p>' : ''}
      ${showGames ? `<section class="kt-page-sec"><h2>Matchups & projections</h2><p class="small muted">Research projections · compare my totals with the book below.</p>${nbaProjectionContext(focusGames)}<div class="projs">${games || '<p class="small muted">No NBA matchups match this view.</p>'}</div></section>` : ''}
      ${showProps ? `<section class="kt-page-sec"><h2>Player projections vs lines</h2><p class="small muted">${esc(data.playerProps?.note || 'Research baselines with exact-line history and current book prices.')}</p>${propAvailability}${playerProps.length ? playerProps.slice(0,3).join('') : '<p class="small muted">No fresh, verified player prices match this view. Stale prices are hidden.</p>'}${playerProps.length > 3 ? `<details class="more-box"><summary>All ${playerProps.length} fresh prop comparisons</summary>${playerProps.slice(3).join('')}</details>` : ''}${(data.playerProps?.holds || []).length ? `<details class="more-box"><summary>Why some players have no projection</summary>${data.playerProps.holds.filter(r => matches(r.name)).map(r => `<p class="small"><b>${esc(r.name)}</b> · ${esc(r.reason)}</p>`).join('')}</details>` : ''}</section>` : ''}
      ${showTrends ? `<section class="kt-page-sec"><h2>Team trends</h2>${(data.teamTrends || []).filter(r => matches(r.team.name,r.team.displayName,r.team.abbreviation) && (!teamsToday.size || teamsToday.has(String(r.team.id)))).map(r => `<article class="card" style="margin-top:12px"><p class="eyebrow">${esc(r.window)} · REGULAR SEASON · ${esc(r.season-1)}–${esc(String(r.season).slice(-2))}</p><h3>${teamMark(r.team,'sm','NBA')} ${esc(r.team.name || r.team.displayName || r.team.abbreviation)}</h3><p>${esc(r.points)} scored · ${esc(r.allowed)} allowed per game</p><p class="small muted">Last ${esc(r.games)} recorded games · ${esc(whenShort(r.first))} through ${esc(whenShort(r.last))}. Team history, not a player projection.</p></article>`).join('') || '<p class="small muted">No team trends match this view.</p>'}</section>` : ''}
      ${opts.embedded ? `${mode === 'news' ? `${propAvailability}<p class="small muted">NBA availability is shown with the player research; no separate NBA news feed is published here.</p>` : ''}${showTrends || mode === 'players' ? `<details class="more-box"><summary>Recorded NBA player history</summary>${trends || '<p class="small muted">No recorded player history matches this view.</p>'}</details>` : ''}</section>` : `
      <details class="more-box"><summary>More recorded player history</summary>${trends || '<p class="small muted">Player game logs are being collected. Current-season trends need at least three recorded games.</p>'}</details>
      ${laterGames.length ? `<details class="more-box"><summary>Upcoming NBA · ${laterGames.length} games after this slate</summary><div class="projs">${laterGames.map(g => nbaGameCard(g)).join('')}</div></details>` : ''}
      <section class="kt-page-sec">${live}</section>`}`;
  };
  return views;
});
