# Taking over from Claude (written by Claude, Dec 7 2026, at the owner's request)

The owner is running out of Claude time. From now on **Codex builds and runs the desk, and Gemini researches and
reviews**. This page is what Claude knew that is not obvious from the code. Read it with the rulebook at the top of
`AGENTS.md`; the rulebook wins any disagreement.

## Who does what now
- **Codex (operator):** the scheduled desk runs, exactly as today (`~/.codex/automations/kook-n-desk-health-and-fix`).
  A desk run never changes code. It writes bugs into its handoff.
- **Codex (builder):** a separate Codex chat the owner opens in `~/Projects/sports-dev`. It fixes the handoff's bugs
  and builds what the owner asks, using the release recipe below. One builder at a time.
- **Gemini:** researcher (`work/gemini/research.sh`, 7:00 and 12:00) and second opinion on every code change before it
  ships: it reads the diff and writes a review note. It never commits, posts or edits outside `work/gemini/`.
- **Owner:** money, the record, rules, legal. Any rule change goes into the rulebook block at the top of `AGENTS.md`.

## The release recipe (never skip a step)
1. `git -C ~/Projects/sports-dev fetch -q origin && git -C ~/Projects/sports-dev rebase origin/main`
2. Change the code in `~/Projects/sports-dev` only, with a test that fails before the fix and passes after.
   Never edit `~/Projects/sports` by hand; the desk runs there.
3. Both suites, from `~/Projects/sports-dev`, with `discover` (a single test module name can break imports):
   `/opt/homebrew/bin/python3 -m unittest discover -s tests` (about 3,050 tests, 4 minutes) and
   `node --test tests/*.test.js` (about 400).
4. Ask Gemini for a review: "Review `git -C ~/Projects/sports-dev diff origin/main` against AGENTS.md and
   docs/TAKEOVER.md. List real bugs only." Fix what is real.
5. Commit as keenroudy22, never the owner's other GitHub login:
   `GH_CONFIG_DIR=/Users/keen/.config/keenroudy/gh GIT_CONFIG_NOSYSTEM=1 git -c user.name=keenroudy22 -c user.email=keenroudy22@users.noreply.github.com commit -m "..."`
6. Release: `GH_CONFIG_DIR=/Users/keen/.config/keenroudy/gh GIT_CONFIG_NOSYSTEM=1 /opt/homebrew/bin/python3 scripts/deploy.py`
   (about 25 minutes; run it in the background). If it fails with "three release races" on a busy morning, check
   whether the commit reached `origin/main` first; if not, rerun once with `--hold-run-lock`. Never run two
   `--hold-run-lock` releases back to back.
7. Watch the hosted build: `GH_CONFIG_DIR=/Users/keen/.config/keenroudy/gh gh run list -R keenroudy22/sports -L 3`,
   then `gh run watch <id> -R keenroudy22/sports --exit-status`. A failed hosted build freezes the site silently;
   `scripts/daily_checklist.py` then says WEBSITE IS STUCK.
8. Open https://keenkooks.com at phone width: no sideways scroll, no "did not load".

## Traps Claude hit (each cost a day once)
- **Banned words on the public site.** `scripts/public_copy.py` BANNED ("the desk", "pipeline", "automated",
  "scan", "ladder step"...) fails the hosted build if any of it reaches `site/data/app/`. Write play reasons in plain
  game words. Admission now refuses such reviews (Dec 7), but check new fields too.
- **Dollar amounts.** Every `$` amount is blocked on X and Discord except the Christmas Tasting Menu's own numbers
  (`social_style.challenge_amounts`; X queue entries need `climbAmounts`). A trailing comma ("$50,") fails the match.
- **Run whitelist.** A file a desk run writes must be in `run.py` WHITELIST or it silently disappears.
- **Test fixtures need relative dates**, or they break on a future day and freeze the site.
- **Append-only record.** Never hand-edit `research/*.json`, `site/data/forecasts.json`, `market-observations/`,
  `tests/integrity-ledger.json`, `data/secret-santa.json` or any `ledger.json`. Corrections are new dated notes.
- **Secrets** live in `~/.config/keenroudy/env`. Never print, log or commit them; change values without echoing.
- **Gemini headless** cannot read `~/.config` (on purpose). Hand it public files such as
  `~/Projects/sports/site/data/app/today.json`, never private ones.
- **Never touch MyGolfLinks** (`~/.mgl`, `~/.config/mgl`, `com.mygolflinks.*`, the cd2324-lgtm login).

## Live things to know (Dec 7)
- **Christmas Tasting Menu** (public, dollars shown): Climb run 6, $50 to $500 by Dec 25, then on to $1,000 (owner,
  Dec 7). One shot: a miss ends it, posted the same day. Courses: Amuse-bouche, Soup, Salad, Fish, Main, Cheese,
  Seconds; the win reaching $500 is Dessert; then Coffee, Petit fours, Digestif, Cordial; reaching $1,000 is the
  Nightcap. Any sport the tools support (NFL, CFB or NBA), one or two alternate legs from different games at -200
  to -220 together. Course 1 has not been served yet. Tell the owner the moment one is picked.
  The launch post on X wrongly said a miss restarts; course posts now say "One shot, no restarts."
- **Teammate injury news** (fixed Dec 7): a neutral web report naming only teammates, dated before the play was
  priced, no longer pulls a player prop. Own-player news, any QB, same-day reports and "against" facts still do.
- **Secret Santa** stays private: its own task, never on X, Discord, the site or in Gemini prompts.
- **Four on the Floor and other owner tickets go site first (Dec 15).** Order: site, then Discord, then X.
  1) Append the ticket to `data/community.json` (append only; never edit an older ticket) with
  `"publishedAt"` set to the current UTC time (e.g. `"2026-12-16T15:02:00Z"`), which must be before its
  `"kickoff"` (the first tip), plus its card in `site/img/tickets/`. 2) Commit as keenroudy22 under the run lock and
  push; the site shows it from `publishedAt` with "Posted here first · X to follow". 3) Schedule its X post through
  Buffer as `community` content (`buffer_post.schedule`, id `community:personal-ticket:...`); the Discord job sends
  it to Plays & Results before the X slot, and the X link fills in on the site once Buffer confirms it. A stamp
  after kickoff is ignored, and a ticket without `publishedAt` still appears only after a pregame X post.

## Open work, in order
0. **Make pick_check say when a play doesn't add up (owner, Dec 7).** Pickens over 5.5 catches went out (and Lamb
   over 7.5 was queued) against Seattle, which allows 19.4 completions a game (1 of 11 opponents over 23.5). Add a
   warning line to `scripts/pick_check.py` for an over when the opponent ranks 25th-32nd in that stat allowed, and
   refuse in `football_reviewed_props.py`/`nba_reviewed_props.py` unless the spec names a reason; also stop the
   automatic model lane from queueing an over the same check would refuse. Rule is already in AGENTS.md section 2.
1. **Ace Bailey (Dec 6, 6+ rebounds):** ESPN showed 5, FanDuel paid. Check the official NBA box score; if it now
   says 6, add a dated correction note and the result flips. Never edit the original row.
2. **NBA in the Tasting Menu.** Use `scripts/stored_ticket.py --climb --spec PATH` with one or two stored
   NBA alternates from different games. The NBA ledger grades the course. Both ledgers and pending reservations
   count toward the same open step and the next course's balance. Review NBA alternates on football off-days.
3. Release-time race with late inactives (Iosivas case): a pass decided after the release check still posted.
4. An append-only "factual update" command for posted plays (news after posting), and a phone alert when a sent
   ticket is passed.
5. Godwin "Jr." name match; `render_due` restores only the 20 newest NBA cards.
7. **Plus-money straights paused (owner, Dec 8, shipped by Claude).** `line_shop.plus_money_refusal` refuses +100 or
   longer in both reviewed-prop tools, and `run.CARD_PROP_PRICES` stops at -101. Owner's goal: win as often as
   possible in public. Re-check at the Tuesday review after about 50 more straights; lift only with the owner's yes.
   Late news on a posted play: `run.sh py scripts/owner_alert.py "title" "message"` sends the owner one phone alert.
8. **Buffer requests (owner, Dec 8: stay under the limit).** The owner pays for Buffer Essentials: 3,000 API requests
   per 30 days, a limit on how often our code talks to Buffer, not on posts. Last 30 days: 1,885 requests, but only
   353 were publishes; status checks (869) and limit checks (387) were two thirds. Cut status polling to one
   confirmation per post and read limits once per run, with a test; story posts are stopped (Dec 8, 83 views on
   average). Target: under 1,500 a month. Reply alerts now say when to reply by (`reply_alert.deadline`).
6. Soup Bowls brief due Dec 12 (`docs/SEASONS.md`). One new post idea a week.
The full product queue is `docs/product-status.json` (with `docs/PRODUCT-IMPLEMENTATION.md`).
