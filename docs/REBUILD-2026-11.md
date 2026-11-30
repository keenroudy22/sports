# Kook'n rebuild (owner, November 29, 2026)

Goal: Kook'n posts researched plays every day on its own, grades them honestly against the closing price,
learns from the results, and grows @keenkooks. The website becomes the place to find the smartest and most
likely plays quickly, with the reasons (price, role, injuries, weather, opponent) on every row.

The owner approved the simplification on Nov 29: props-first Best Bets with a daily Chef's Pick, one fun ticket
a day, and the Climb. New moneyline, spread, total, CBB-side, first-quarter-parlay and Daily Double picks are
paused. No paid odds feed: prices come from SharpAPI Free (DraftKings, FanDuel), ESPN and Kalshi's free public API.
How the public record counts does not change. Status here is updated as each item ships with evidence.

## 1. Process (target Wednesday, Dec 2)

| ID | Item | Done when | Status |
|---|---|---|---|
| R1 | One-page rulebook prompt and 7-run schedule in the Codex daily task | Saved in the app; first run follows it | Done Nov 29. The 7:30 PM run followed the corrected prompt (plays are never capped by the four-post limit); later edits are installed in the app database with backups |
| R2 | Desk-reviewed football prop route (`scripts/football_reviewed_props.py`) | Released; a reviewed NFL prop reaches X, Discord and the site | Released Nov 29 (e1c805a95, hosted run 46291787174 passed); awaiting first live play |
| R3 | Deadline backstop (`scripts/backstop.py`, in the five-minute worker) | If a window's deadline passes with no play, the desk admits the top-ranked eligible play itself; tested, then seen live | Live Nov 29: admitted Allen Graves and Paul Reed (6 PM NBA), Jalen Nailor (SNF) and Keaton Wagler (8:30 NBA); all reached Discord and all but Reed reached X. Per-window minimum 1, 2 from three games, 3 from six; a stuck recap no longer blocks plays after 10 AM |
| R4 | Overnight and weekly Codex tasks rewritten to the rulebook | Saved; they grade, recap and learn without appending rules | Done Nov 29 (prompts saved and confirmed in the app database) |
| R5 | AGENTS.md cut to the rulebook, never-bend rules and operations; history moved to `docs/AGENTS-HISTORY.md` | Released with doc tests passing | Next |
| R6 | Paused products removed from the automated paths | No scheduled job prepares or posts them | Planned |
| R7 | Remove the remaining blocks found on Nov 29 | Each fixed, tested and released | Done Nov 29: reviewed props skip the model caption check; they expire two hours after admission, not at the next desk run; only the player's own news holds them, not a quarterback's; NBA reviews keep hard holds only (no screenshot receipt or report clock) and take a short spec; the desk's commit rebuilds the report index so releases stop failing on a stale index; a second play in one window may post on X ten minutes after the first instead of missing its slot (Paul Reed, Nov 29) |

| R8 | Fun ticket, Chef's Pick and Climb have routes the operator can use | Each admits through one command and the release worker | Released Nov 29: `scripts/stored_ticket.py` prices 2-4 legs from stored captures and multiplies them, labeled as such (NFL/CFB at DraftKings or FanDuel, NBA at DraftKings main lines, graded automatically); `--climb` builds the next Climb step the same way; `scripts/daily_chef_review.py --pick ID` names the Chef's Pick. A 2u Chef stake is still a separate change. Awaiting first live use |

## 2. Formulas (target Sunday, Dec 6)

| ID | Item | Done when | Status |
|---|---|---|---|
| F1 | Kalshi capture: NFL and NBA player ladders and game lines (`scripts/kalshi_capture.py`) | Bounded free reads, private append-only store with tests, used in ranking | Built Nov 29: 13 requests read all 12 series; every game and player matched; median 1.3 points from the books' no-vig price. Raw quotes stay private until a terms review. Used by the backstop; scheduled captures next |
| F2 | Fair price at the exact line: each source's no-vig chance; DraftKings alternate ladders and Kalshi thresholds fill in other lines; one consensus | Unit-tested; shown on the board | Planned |
| F3 | Value = consensus fair chance minus what the best offered price needs. Best Bets rank by value; Most Likely ranks by fair chance at −250 or better; the model projection only breaks ties | Used by the desk ranking and the backstop | Planned |
| F4 | Factor chips with measured weights: injury or role news after the price was captured, wind and rain, opponent allowed-by-position, line movement | Chips on every row; weights start at zero and are learned weekly | Planned |
| F5 | Fix the 51% artifact: anchor every calibrated chance to the book's fair price, not to 50% | Prop chances no longer cluster at 50 to 52% | Planned |
| F6 | Grade every play against the closing consensus price, not only line movement | Proof numbers by market on the site and in the weekly review | Started Nov 29: a private Kalshi read 3 to 20 minutes before every NFL and NBA start window gives each play a closing reference (the Nov 28 audit matched 0 of 31). Grading against it next |
| F7 | Backtest F2 and F3 on stored captures and finals before they drive the backstop | Written result, kept even if it fails | Done Nov 29, negative: DraftKings and FanDuel almost never disagree enough to create value (6 of 4,636 NFL sides); top 3 a day by value went -1.3% (NFL +0.5%, CFB -2.6%), no better than the desk's own props (about break-even). Steady pattern: overs lost about 9%, unders about even. Backstop now screens broken quotes, ranks unders first and allows one sane book. A true edge needs a sharp reference: Kalshi history starts Nov 29. Report: work/owner-prompts/backtest-price-first-2026-11-29.md (private) |

## 3. Website (target Sunday, Dec 13)

| ID | Item | Status |
|---|---|---|
| S1 | Today rebuilt as four short lists: Best Bets, Most Likely, Best Value, What Changed. Each row: player, line, best book and price, fair price, value, factor chips | Planned |
| S2 | Book Disagreement board: lines where DraftKings, FanDuel and Kalshi disagree | Built Nov 30: Players › Best price (`#research/prices`) lists player lines where DraftKings and FanDuel differ by a full line or at least 2 points of break-even chance (NFL, CFB, NBA), with the easier/better book for each side. Kalshi waits on its terms review |
| S3 | News to line tracker: injury news and whether each affected line has moved yet | Planned |
| S4 | Weather board for outdoor football | Planned |
| S5 | Proof page: every pick against the closing price, by market, wins and losses | Started Nov 30: Results shows "Did the market move our way?" by sport (football: posted line vs the last comparable line; NBA: the last stored same-book price before tip, at least 30 minutes after posting, `market_move`). A true close needs captures nearer the start |
| S6 | Trim views nobody uses; fast and readable at phone width | Built Nov 30 (site cleanup): five destinations (Today, Results, Climb, Players, Join) with every old link redirected; Today shows the card in order (Chef's Pick, straights, Daily Double, parlays, Climb), then every game, then results; the stale Prep List, Underdog watch, Kook vs. Book, research shortcuts, More sports, Trials tab and retired NBA research cards are gone |

## 4. Posts and growth (alongside, target Sunday, Dec 6)

| ID | Item | Status |
|---|---|---|
| G1 | Post templates redone: play, Chef's Pick, fun ticket, win, morning recap, themed post; one card style | Started Nov 29: Today's Menu, the daily 10:15 hub post (yesterday's record, today's slate, a quote of yesterday's best win), and the 2u Chef's Pick named at admission. Named series and big slip cards next |
| G2 | At most four automated X posts a day | In the rulebook; enforcement planned |
| G3 | Occasions calendar Dec to Mar: 12 Days of Christmas parlays (Dec 14 to 25), Christmas Day NBA, bowls, New Year's Eve longshot, NFL playoffs, Super Bowl, March Madness | Planned |
| G4 | Weekly growth scorecard: views, replies and follows by post type; one experiment a week | Planned |
| G5 | Owner: X Premium, a pinned start-here post, 20 minutes of replies a day from @keenkooks | Owner |
