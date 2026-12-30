# Public website boundary

NBA game-only views load `app/nba.json`; player views additionally load
`app/nba-props.json` (64KiB warning). The latter carries the same up-to60
comparisons, exact prices, history, role reviews, holds and source times formerly
embedded in nba.json. No private capture journals are exposed. Failed detail
loads show a retry message, never invented estimates. Today game cards retain
the historical gap percentiles and comparison counts, plus the prices used by
the football projection sheets. Model ranges and full source comparisons live
in game details.
Individual NBA game pages use `app/nba-props/<numeric-event-id>.json` when listed
in the schedule build. Each file contains every qualifying comparison for that
matchup, including rows outside the slate preview. The matchup files carry
quote identities and terms, holds, projection ranges, minutes and exact-line
history counts. Each matchup file lists field names once in `columns` and
stores values in the same order in each row. The browser also reads older
object rows and uses the featured board if the matchup file is missing,
malformed or from a different build. The slate preview retains its fuller
editorial details and source links.
Games outside the index use the existing player directory.

`app/record.json` Climb route includes a public weekly summary (Eastern week dates,
posted count, remaining allowance, maximum steps and legs). It omits private reservation
IDs. This is a cadence limit, not a promise of future tickets or a new file family.

The Pages upload is the complete `site/` folder. Hiding a field or tab is not access control.
`scripts/publication_guard.py` now checks that exact folder after generation and before upload; it performs no
network calls and changes nothing. New file families require a reviewed allowlist update and fixtures.

## Reviewed public families

| Family | Public purpose |
|---|---|
| Site HTML, CSS, JavaScript and approved brand assets | The application itself, including lazily loaded `app-more.js`, `app-player.js`, `app-games.js`, `app-football-game.js`, `app-kvb.js` and fingerprinted `research.css`. `app-kvb.js` renders the public Today-page comparison cards from the already-reviewed line and player-chart payloads; it adds no data source, pick or authenticated premium boundary. |
| `kookn-mark.png` | 512-pixel ticket-mark avatar for the existing Discord publisher; `kookn.jpg` remains the legacy card asset. |
| `kookn-chef.png` | Owner-supplied clay-chef publisher avatar as of October 7; the server retains the ticket mark and immutable legacy attachments stay unchanged. |
| Dated NFL/CFB trend `-part-N.json` files | Complete player/stat groups split at one megabyte and loaded through the existing trend index. No threshold rows are omitted. |
| `data/research.json`, `forecasts.json`, scoreboards | Published selections, original forecasts, corrections and honest performance evidence. Preserve them. |
| Schedule, sports, line catalog, histories, identities, depth and research context | Existing public factual research and provenance; commercial permissions remain in SOURCE-RIGHTS.md. |
| `data/desk-notes.json` | Already-validated, bounded homepage research notes. Not the private operating desk. |
| Displayed scores (`v2` on football cards, `projection` on basketball games) | Our stored forecast averaged with the book's current spread and total (`scripts/live_line.py`), kept from the last pregame build once a game starts. The stored forecasts and their grades are unchanged. |
| `data/app/best-lines.json` | The short Favorite lines list (`scripts/best_lines.py`): at most eight player lines for the next game day, one a player and two a game, each with its best price, the other book's line, a one-sentence reason built from stored prices or box scores (books hang different numbers, or a teammate just went out), his last ten games and any stored line move. Players on a posted play or ticket are left out. No projection and no private ticket. |
| `without` and `lineHistory` in `data/app/games/NBA-<id>.json` | Season points and minutes with and without a listed-Out teammate, from stored box scores; and each time the stored DraftKings spread or total changed. |
| `data/app/today-hero.json` | Today's first paint, under 4 KB (`payload_budget.py` limit; the builder trims to 3.5 KB): today's unsettled best bets, plus the next on-the-card game day for a league with none today, copied from the published rows (title, price, book, kickoff, posted chance and break-even, the card's `data/cards/` path), the Climb's status from the rung ledger and the last graded game day's W-L. No new fact, price or pick; the full `today.json` replaces it on arrival. |
| `data/app/` reviewed routes | Derived page data with projections, histories, quotes, sample and freshness information. This includes the full `record.json` (including the current Climb route's ledger-backed steps and clearly labeled future plan), the small `lines.json` manifest with `lines-NFL.json` and `lines-CFB.json`, dated NFL/CFB trend shards plus their index, and the separate CFB defense table. |
| `data/feed.xml`, `data/cards/`, `img/` | Approved public feed and artwork, including the current `data/cards/climb-route.png` rebuilt from the ledger and slate each publish. Do not rewrite posted attachments merely for a new look. |
| `kookn-chef-clip.png` | The 128-pixel copy of `kookn-chef.png` for the Kitchen Ticket chef clip on the rail (owner, Oct 7, decision 22). Exactly this one root file. |
| Kitchen Ticket fields in `today.json` / `today-hero.json` | `prep` (Prep List rows chosen by `build_site.prep_list` from the trend shards), `lastSlate`, `season` (the current-season best-bet W-L), and on straight plays `side`, `ticketWhy`, `ticketBut` (saved reasons, verbatim or a named template, guarded), `hitStrip` (stored box-score values), `held` (the A-22/A-23 hold kind on the play's market, with its real `recentFull` volumes) and `quote` (the latest fresh same-book board quote, never from a held row); the hero also carries each game's two teams' names and colours. `deskRuns` stays only in ignored `work/desk-status.json`, never these public files. No new public file family, price or pick. |
| Held line fields in `lines-<L>.json` | `roleHold` ('workload' or 'qb'), `recentFull` (three real full-game volumes) and `recentVolume` on rows already under a role hold; never the held projection. |
| Game context in `today.json` and `games/<id>.json` | `gap`, `tier`, `window`, `conference` (from the game or the dated `data/team-conferences-cfb.json` table, the public ESPN standings feed), `ranked` when stored, numeric `bettable` and checked `bettableParts`, the strip's `look` line, `plainGap`, `garbageTime`, and `whyDiffer` (the larger difference's lead and drivers plus `markets.spread`/`markets.total`, each driver with its template `text`, `direction`, `weight` and the `numbers` it used) from existing forecasts, box scores, stored NWS weather and captured prices. These are research display fields, never play admission or a result. Player line rows also carry the descriptive 21+-point `garbageTime` flag. No new feed, price or file family. |
| `bowlCheck` on CFB postseason games in `today.json` and `games/<id>.json` | The reviewed lineup check from `data/bowl-checks/<season>.jsonl` (repo data, not uploaded): `status` (`pending`, `clear` or `changed`), `held`, `adjusted`, `adjustment` (`homePoints`, `totalPoints`, and the `homeLine` and `bookTotal` the checker saw, on an adjusted `changed` check, whose card `v2` is the stored forecast moved by the points, then halfway to that line, and flagged `adjusted`; its player rows stay ungraded), `title`, the short public `note`, `checkedAt` and the https `sources` the checker read. While held (`pending` or `changed`) the card carries no `v2`, `lean`, `value`, `marketRead`, `upsetWatch`, `whyDiffer` or game-page `forecast`/model reads, and that game's board rows carry no `grade` (the `gradeNote` says why). Stored forecasts are unchanged. No new file family. |
| `card` on `record.json` picks | The `data/cards/<id>.png` path of a play that went out (X or Discord delivery evidence), so the results calendar can link the card; `null` otherwise. The path, not a new image, fact or count. |
| `delivery.originalX` on published pick rows | Canonical public Kook’n X status URL when the same pick has a confirmed Sent receipt and the status number matches. Scheduled, cancelled, deleted and unrelated receipts supply no link. Private posting logs, captions and Buffer or Discord identifiers are excluded. |
| `p/<pick-id>.html` | Generated share preview for a posted public NFL, CFB, NBA or CBB pick. Uses the recorded selection, price, book and a public card present in the artifact, with the house preview as fallback. Opens the existing pick detail. |
| `dossier` on new published play rows | The already-admitted play's bounded reasons, counterpoints, verified status reports, stored weather, DraftKings/FanDuel captured line history, original model-versus-line figure, existing history and public source links. The first captured price is labeled `firstCaptured`, not a sportsbook opener; `open` stays null without true opening evidence. Missing evidence remains absent or explicitly partial. It consumes no extra research or odds requests and changes no grade or record. |
| `data/app/vegas.json` | Vegas vs reality (owner approved Oct 7): closing-line accuracy by league, computed at build time by `scripts/vegas.py` from the committed football, basketball and soccer stores. Counts, rates, average misses, seasons, sources and computed facts only; no picks, live prices or private fields. Exactly this one path; 64 KB warning budget. |
| `data/sports.json` and `data/app/cbb.json` spread quotes | The existing ESPN CBB scoreboard supplies DraftKings pregame home and away spreads and American odds. Store only verified paired numbers, the book, and the observation time. The CBB comparison expires quotes after four hours or at tip. The historical first total keeps its own source and time. |
| `data/app/players/CBB.json`, `data/app/players/CBB/<shard>.json` | College-basketball player finder and detail shards built only from captured official ESPN box scores. Public rows carry identity, team, dated game logs and, where the sample clears the named guardrails, a transparent minutes/rate research baseline for points, rebounds, assists, threes and common combinations. The baseline is labeled ready, early or held; it is not a calibrated probability, sportsbook quote or official pick. Raw capture journals, request diagnostics and the append-only box store remain outside `site/`. |
| `data/app/games/NBA-<id>.json`, `data/app/games/CBB-<id>.json` | Single-matchup copies of the reviewed schedule or saved score data, the two teams’ public player directory rows, and exact terms for open receipt-backed NBA props. Book quotes use the existing NBA matchup prop files. |
| `marketPlayers` on NFL and CFB game files | Public athlete ID, name, position, team ID and abbreviation for players with a captured matchup market. The chart and matchup continue to use the original odds and projection sources. |
| `contractBonuses` on selected NFL game files | Curated public reports in `data/nfl-contract-bonuses.json`. Each dated pregame snapshot contains the player's public identity, incremental bonuses, season totals and thresholds, plus HTTPS sources for the terms and stats. No new file family or feed. |
| `data/app/contract-bonuses.json` | The same approved incentive snapshots in one index, with matchup, kickoff and availability of the internal game link. Built offline from the curated file and existing schedule and final stores. |

The check rejects unknown paths, symlinks, known owner-only files, credential-bearing JSON fields and selected
recognizable token/webhook patterns. It reports only file paths and reason codes, never matched values. Private
health/reliability, live pilot state, raw posting logs, keys and unreviewed policy exports do not belong in `site/`.

This narrow guard is not a complete secret scanner, an image-content inspector, a license clearance, or a promise
that existing published research/model outputs are proprietary. It deliberately does not delete provenance or
change stored records. Future premium fields need a reviewed server-side entitlement boundary; do not add a hidden
public JSON file and call it paid access. No accounts, billing, feed expansion or data removal is authorized here.

- `data/app/nba.json`: NBA-only stored schedule/scores, research team projections, explicitly labeled regular-season player logs, team scoring/allowed trends with sample dates, frozen research-card text/links and qualified research Prep List rows. No football record, private capture timing, social state or unverified prop prices. Budget 64 KiB; fetched only in lazy NBA Today. `data/cards/nba-projections-YYYY-MM-DD.png` and `nba-trends-YYYY-MM-DD.png` use the existing reviewed PNG-card family; private snapshots and delivery/review state are not uploaded.

- `data/cards/nba-trial-preview.png`: fixed owner-review sample copied byte for byte from `design/final/nba-trial-preview.png`; uses a real October 9 two-sided opening-game quote. The image says NBA TRIAL PREVIEW and no play posted. It is not an admitted bet, record line or social post.

- `data/app/nba.json` also carries bounded `playerProps`: up to60 fresh DK/FD exact two-sided comparisons,
  research minutes/rate projections, sample season/dates, historical scaled range (not a prediction interval),
  exact-line last5/last10/recorded-season hit counts, source times and named holds. Historical rates are not
  forecast probabilities. Private roster/quote/forecast ledgers and review/delivery state stay outside the upload.
  `data/cards/nba-props-YYYY-MM-DD.png` and clearly titled `nba-props-preview.png` reuse the approved PNG
  research-list family; no new upload path or official-record lane.

- NBA player comparisons may include a dated `roleReview`: exact player/team/game, a short paraphrased
  role explanation, checked time and public source links. Explicit analyst/reported minutes may replace
  the research minutes input, preserving the old baseline and identifying the estimate, not a coach limit.
  Role-only reports never invent minutes; existing injury/price/roster holds win. Rate history and true
  hit counts remain separate. No public raw journal, new path, calibrated chance or official prop admission.

- CBB player projections use observed regular-season minutes and box-score production only. Projected
  minutes blend the last-three and last-five medians; per-minute production blends recent and season
  rates. Fewer than three appearances or a projected role below ten minutes is held, and five-game
  samples with stable minutes are distinguished from early/volatile samples. A manually entered book
  line is local comparison input, not captured price evidence. The UI may show projection gap and exact
  historical hit counts, but neither is a win probability or proof of value at an unverified price.

- `data/cards/straight-card-YYYY-MM-DD-<16hex>.png`: the native Kitchen Ticket
  summary of two to ten individually X-confirmed official straights, with original
  exact wagers/books/prices/units. Membership is frozen in the private posting log;
  no private metadata or new record row is uploaded. The existing daily Final
  reuses those terms and links to the summary only after its actual X receipt.
  NBA Trial, personal/fun tickets and Climb stay outside this image. No new feed,
  scheduler or budget; existing image guard and retained-attachment rules apply.

October29 NFL first-quarter history: existing player-shard `firstQuarter` rows may
use the public nflverse PBP release page as `source`, with the actual quarter
capture time. Only observed car/rushYds/rec/recYds enter the player UI. Exact
GSIS/ESPN identities, official full-game counts/totals, period and team checks
apply. Missing values remain unknown. Internal source artifacts, per-play proof,
request diagnostics and hashes stay in the append-only box-score store; they are
not added as arbitrary public file families. The source-details text credits
nflverse and ESPN. No quarter wagering/model admission is implied.

October29 passing extension: the existing NFL `firstQuarter[].stats` also carries
verified `att`, `cmp` and `passYds` for official passers. Separate full-game passing
reconciliation excludes sacks/conversions. The existing player tabs/chart read
these through explicit `q1_` display keys; those keys do not authorize quarter
markets, full-game quotes, probabilities or projection grades.

### November 16 privacy boundary

Community results use an explicit public projection. Private ticket accounting,
source paths, arbitrary new fields and money-bearing settlement notes stay out
of the website. Public units still derive from the untouched accounting ledger.
The upload guard also rejects personal-money field names recursively.

Five pre-policy ticket images containing personal amounts were removed from the
publish folder after exact private copies were verified. Their SHA-256 hashes
are denied by the upload guard even if renamed. Sent social attachments and Git
history are not erased by this website change. The private archive manifest is
in the November 16 operator evidence, outside the public upload.

The source repository is also public. Original personal accounting inputs were
preserved byte-for-byte under the owner's private configuration before removing
the raw accounting ledger and private ticket fields from the current checkout.
The hosted build now uses `data/community-settlements.jsonl`, an append-only unit
projection with the same settled outcomes and units. Default accounting appends
write privately and then append the safe projection idempotently. Repository
regressions reject reintroduced raw accounting inputs or unreviewed ticket fields.
Existing public Git history remains a documented limitation.
