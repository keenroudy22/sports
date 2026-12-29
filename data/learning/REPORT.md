# What the kitchen learned, 2026-12-29

12479 recorded candidate rows, 9081 distinct game/side/player observations, 12206 graded. Closing line value is how far the market moved toward our side by kickoff; it is the first thing learning trusts.

## Changes this week

- **Climb/alternate-offers** ladderSegments: 0 to 0. Weekly stored pregame alternate offers versus official final boxes.
- **CFB/prop** calibration: 0.18 to 0.21. Calibrated chances predicted the later record better than the raw ones.
- **researcher** domains: {'preferDomains': ['si.com', 'on3.com', 'sports.yahoo.com', 'abqjournal.com', 'steelers.com', 'chicagobears.com', 'seahawks.com', 'navysports.com'], 'avoidDomains': ['goduke.com', 'rolltide.com', 'startribune.com', 'storage.googleapis.com']} to {'preferDomains': ['si.com', 'on3.com', 'sports.yahoo.com', 'abqjournal.com', 'steelers.com', 'chicagobears.com', 'philadelphiaeagles.com', 'seahawks.com'], 'avoidDomains': ['rolltide.com', 'startribune.com', 'storage.googleapis.com']}. Which sites the researcher cites keep checking out.
- **CFB/prop:passYds** twoWay.trust: 0.879 to 0.893. CFB/prop:passYds trust 0.88 to 0.89.
- **CFB/prop:rec** twoWay.trust: 0.961 to 0.972. CFB/prop:rec trust 0.96 to 0.97.
- **CFB/prop:rushYds** twoWay.trust: 0.958 to 0.969. CFB/prop:rushYds trust 0.96 to 0.97.
- **NFL/prop:passYds** twoWay.trust: 0.863 to 0.852. NFL/prop:passYds trust 0.86 to 0.85.

## Direction changes

Owner-approved bounded moves (2026-10-07): they only tighten, pause, shift weight between approved categories, or restore what they tightened. Nothing loosens below the Oct 7 baseline, no market is added, and the record and published plays are untouched.

Applied:
- none

In force now:
- NFL rec/plus_money: edge bar +2 since 2026-12-08
- NFL totals: paused as a best bet since 2026-10-08 (research and shadow only); edge bar +8 since None

Report only (nothing loosens):
- Diagnostic only after October31 owner reset: Weekend card back to 5 best bets (since the cut 41-39, 51% vs 50% break-even).
- Diagnostic only after October31 owner reset: Fun tickets back to their usual shape (4 wins in the next 10).
- No Climb rung for 10 straight days with 2+ games. Nothing was loosened.

## Segments (published since their last change)

- CFB/moneyline (min edge 1): published 2-4, -2.40u; near misses 0-0, +0.00u
- CFB/moneyline/plus_money (min edge 1): published 0-8, -8.00u; near misses 0-0, +0.00u
- CFB/parlay/plus_money (min edge 1): published 0-0, +0.00u; near misses 0-0, +0.00u
- CFB/prop:passYds (min edge 5): published 5-1, +3.51u; near misses 3-9, -6.37u
- CFB/prop:rec (min edge 5): published 2-1, +1.20u; near misses 5-11, -6.56u
- CFB/prop:rec/plus_money (min edge 5): published 5-4, +2.04u; near misses 0-0, +0.00u
- CFB/prop:recYds (min edge 5): published 2-2, -0.30u; near misses 12-10, +0.63u
- CFB/prop:recYds/plus_money (min edge 5): published 0-0, +0.00u; near misses 0-0, +0.00u
- CFB/prop:rushYds (min edge 5): published 6-5, +0.29u; near misses 13-11, +0.39u
- CFB/prop:rushYds/plus_money (min edge 5): published 2-0, +2.08u; near misses 0-0, +0.00u
- CFB/spread (min edge 1): published 1-2, -1.05u, closing line value -0.17 points (90% -0.33 to +0.00, n 3); near misses 0-0, +0.00u
- CFB/spread/plus_money (min edge 1): published 0-0, +0.00u; near misses 0-0, +0.00u
- CFB/total (min edge 1): published 17-20, -4.10u, closing line value +0.19 points (90% -0.12 to +0.54, n 37); near misses 0-0, +0.00u
- CFB/total/plus_money (min edge 1): published 1-1, +0.00u, closing line value -2.00 points (90% -2.00 to -2.00, n 2); near misses 0-0, +0.00u
- NFL/moneyline (min edge 1): published 1-0, +0.93u; near misses 0-0, +0.00u
- NFL/moneyline/plus_money (min edge 1): published 0-1, -1.00u; near misses 0-0, +0.00u
- NFL/parlay/plus_money (min edge 1): published 0-0, +0.00u; near misses 0-0, +0.00u
- NFL/prop:att (min edge 5): published 2-0, +1.94u, closing line value +0.00 points (90% +0.00 to +0.00, n 1); near misses 0-0, +0.00u
- NFL/prop:att/plus_money (min edge 5): published 0-0, +0.00u; near misses 0-0, +0.00u
- NFL/prop:car (min edge 5): published 1-3, -2.10u, closing line value +0.00 points (90% +0.00 to +0.00, n 4); near misses 0-0, +0.00u
- NFL/prop:car/plus_money (min edge 5): published 1-2, -0.96u, closing line value -0.67 points (90% -1.00 to -0.33, n 3); near misses 0-0, +0.00u
- NFL/prop:cmp (min edge 5): published 1-1, -0.14u, closing line value +0.00 points (90% +0.00 to +0.00, n 2); near misses 0-0, +0.00u
- NFL/prop:cmp/plus_money (min edge 5): published 0-2, -2.00u, closing line value +0.00 points (90% +0.00 to +0.00, n 2); near misses 0-0, +0.00u
- NFL/prop:passYds (min edge 5): published 1-2, -1.12u, closing line value +2.67 points (90% +0.67 to +5.00, n 3); near misses 0-1, -1.00u, closing line value -8.00 points (90% -8.00 to -8.00, n 1)
- NFL/prop:rec (min edge 5): published 6-2, +3.41u, closing line value +0.00 points (90% +0.00 to +0.00, n 7); near misses 0-1, -1.00u, closing line value +0.00 points (90% +0.00 to +0.00, n 1)
- NFL/prop:rec/plus_money (min edge 5): published 8-17, -7.24u, closing line value -0.04 points (90% -0.12 to +0.00, n 25); near misses 0-0, +0.00u
- NFL/prop:recYds (min edge 5): published 13-5, +6.99u, closing line value +0.59 points (90% -0.18 to +1.41, n 17); near misses 3-1, +1.76u, closing line value +0.75 points (90% -1.50 to +3.00, n 4)
- NFL/prop:recYds/plus_money (min edge 5): published 1-1, +0.05u, closing line value -2.00 points (90% -2.00 to -2.00, n 2); near misses 0-0, +0.00u
- NFL/prop:rushYds (min edge 5): published 1-3, -2.12u, closing line value -0.75 points (90% -2.50 to +1.00, n 4); near misses 0-0, +0.00u
- NFL/prop:rushYds/plus_money (min edge 5): published 0-0, +0.00u; near misses 0-0, +0.00u
- NFL/spread (min edge 1): published 0-0, +0.00u; near misses 0-0, +0.00u
- NFL/spread/plus_money (min edge 1): published 0-0, +0.00u; near misses 0-0, +0.00u
- NFL/total (higher-bar caution): published 0-4, -4.00u, closing line value -0.50 points (90% -1.00 to +0.12, n 4); near misses 25-22, +1.23u, closing line value +0.19 points (90% +0.00 to +0.41, n 47)
- NFL/total/plus_money (min edge 1): published 0-0, +0.00u; near misses 0-0, +0.00u

## Two-way Autopilot learning

- Applied trust:CFB/prop:passYds: CFB/prop:passYds trust 0.88 to 0.89.
- Applied trust:CFB/prop:rec: CFB/prop:rec trust 0.96 to 0.97.
- Applied trust:CFB/prop:rushYds: CFB/prop:rushYds trust 0.96 to 0.97.
- Applied trust:NFL/prop:passYds: NFL/prop:passYds trust 0.86 to 0.85.
- Waiting for a second Tuesday: trust:NFL/prop:att (NFL/prop:att trust 0.88 to 0.88).
- Waiting for a second Tuesday: trust:NFL/prop:rec (NFL/prop:rec trust 0.96 to 0.96).
- Waiting for a second Tuesday: trust:NFL/prop:recYds (NFL/prop:recYds trust 0.97 to 0.95).
- Waiting for a second Tuesday: trust:NFL/prop:rushYds (NFL/prop:rushYds trust 0.76 to 0.75).

## Player chances

- CFB/prop: 5917 graded projections; our favoured side came in 53.1% against a raw 60.6%; tested shrink k 0.21 (previous: 0.18).
- NFL/prop: 8394 graded projections; our favoured side came in 50.8% against a raw 61.4%; tested shrink k 0.04 (previous: 0.07).

## What each rule refused

- bar-4: 109 graded, 52-57, -12.39u, closing line value -0.01 points (90% -0.46 to +0.39, n 35)
- best_quote_by_ev: 245 graded, 100-143-2, -55.25u, closing line value -0.44 points (90% -0.61 to -0.27, n 237)
- card_cap: 1833 graded, 931-896-6, -64.70u, closing line value +0.09 points (90% +0.03 to +0.15, n 1331)
- cfb_jurisdiction: 47 graded, 25-22, +1.20u, closing line value -0.37 points (90% -0.77 to +0.05, n 31)
- daily_exposure: 1585 graded, 807-775-3, -89.21u, closing line value +0.00 points (90% -0.06 to +0.06, n 1251)
- expiry_ok: 20 graded, 12-8, +2.51u
- fresh_quote: 547 graded, 307-240, -14.17u, closing line value +0.05 points (90% -0.11 to +0.20, n 168)
- held: 3307 graded, 1737-1554-16, -77.99u, closing line value -0.06 points (90% -0.11 to -0.01, n 1530)
- lean_daily_cap: 26 graded, 11-15, -4.67u, closing line value -0.50 points (90% -0.86 to -0.14, n 26)
- lean_edge: 8 graded, 3-5, -2.26u, closing line value -1.25 points (90% -2.62 to -0.12, n 8)
- lean_nothing_against: 593 graded, 290-301-2, -41.92u, closing line value +0.08 points (90% -0.02 to +0.19, n 588)
- learned_pause: 275 graded, 114-156-5, -50.28u, closing line value -0.14 points (90% -0.29 to +0.02, n 275)
- longshot_one_per_day: 0 graded, 0-0, +0.00u
- moneyline_projection_agreement: 395 graded, 115-280, -46.22u
- not_duplicate: 90 graded, 40-50, -12.60u, closing line value +0.03 points (90% -0.12 to +0.20, n 80)
- one_book: 3905 graded, 1991-1908-6, -286.32u, closing line value +0.07 points (90% +0.02 to +0.13, n 2226)
- plan_selection: 4112 graded, 1994-2114-4, -384.02u, closing line value +0.08 points (90% +0.04 to +0.12, n 3967)
- player_overlap: 197 graded, 113-84, +16.47u, closing line value +0.01 points (90% -0.18 to +0.22, n 173)
- player_projection_sanity: 2 graded, 2-0, +1.43u, closing line value +0.00 points (90% +0.00 to +0.00, n 1)
- prop_calibrated_value: 1091 graded, 556-535, -66.78u, closing line value +0.47 points (90% +0.37 to +0.56, n 805)
- prop_context: 46 graded, 11-35, -21.57u, closing line value -0.26 points (90% -0.45 to -0.10, n 42)
- prop_injury_clear: 63 graded, 32-31, -2.20u, closing line value +0.11 points (90% -0.21 to +0.43, n 63)
- prop_market_not_trailing: 723 graded, 371-352, +6.72u, closing line value +0.47 points (90% +0.37 to +0.58, n 719)
- prop_not_in_longshot: 238 graded, 130-108, +8.09u, closing line value +0.00 points (90% -0.16 to +0.17, n 203)
- prop_one_per_player: 16 graded, 9-7, +1.09u, closing line value +0.00 points (90% -0.64 to +0.64, n 11)
- prop_price_floor: 5 graded, 2-3, -2.15u, closing line value +0.67 points (90% +0.00 to +1.00, n 3)
- prop_raw_edge: 127 graded, 62-65, -20.21u, closing line value +0.00 points (90% -0.06 to +0.06, n 84)
- prop_settled_role: 162 graded, 77-85, -17.76u, closing line value +0.01 points (90% -0.21 to +0.21, n 121)
- prop_window_cap: 160 graded, 78-82, -16.01u, closing line value +0.31 points (90% +0.12 to +0.50, n 160)
- qb-change-recent: 65 graded, 34-31, -1.70u, closing line value -0.06 points (90% -0.32 to +0.21, n 34)
- qb_available: 43 graded, 15-27-1, -12.90u, closing line value +0.16 points (90% -0.30 to +0.59, n 43)
- side_in_private_review: 2 graded, 1-1, -0.26u
- stingy_over: 117 graded, 42-75, -38.42u, closing line value -0.14 points (90% -0.33 to +0.03, n 117)
- straight_price_margin: 117 graded, 51-66, -15.86u, closing line value -0.35 points (90% -0.50 to -0.23, n 110)
- straight_price_pause: 3 graded, 2-1, +1.65u, closing line value -1.33 points (90% -2.33 to -0.33, n 3)
- ticket_research: 0 graded, 0-0, +0.00u
- totals_policy: 195 graded, 92-103, -16.92u, closing line value +0.02 points (90% -0.14 to +0.16, n 195)
- two_sided_straight: 22 graded, 9-13, -4.47u, closing line value +0.36 points (90% -0.04 to +0.73, n 22)
- withdrawn_quote: 11 graded, 5-6, -0.12u, closing line value -0.22 points (90% -0.67 to +0.00, n 9)
- x_window: 879 graded, 461-414-4, -27.08u, closing line value +0.03 points (90% -0.06 to +0.12, n 308)

## The judge

- published: 175 graded, 81-94, -15.23u, closing line value +0.07 points (90% -0.12 to +0.29, n 121)
- argues against: 32 graded, 9-23, -13.84u, closing line value +0.02 points (90% -0.31 to +0.36, n 29)
- rule of thumb: 2072 graded, 1100-960-12, -21.60u, closing line value -0.04 points (90% -0.09 to +0.02, n 1057)
- unsure: 10 graded, 4-6, -2.32u, closing line value -1.10 points (90% -1.70 to -0.50, n 10)

## Sources the researcher cited

- 1069thefan.com: 7 of 8 checked out
- 146.freechallenge.14.racing.cbssports.com: 0 of 2 checked out
- 49ers.com: 8 of 9 checked out
- abc7.com: 1 of 1 checked out
- abcnews.com: 2 of 2 checked out
- abqjournal.com: 30 of 34 checked out
- accsports.com: 4 of 5 checked out
- actionnetwork.com: 4 of 4 checked out
- admin.theacc.com: 3 of 5 checked out
- ajc.com: 8 of 8 checked out
- amp.nfl.com: 5 of 8 checked out
- aol.com: 3 of 3 checked out
- api.weather.gov: 1 of 1 checked out
- appstatesports.com: 4 of 4 checked out
- arizonasports.com: 10 of 10 checked out
- arizonawildcats.com: 8 of 9 checked out
- astateredwolves.com: 2 of 2 checked out
- athlonsports.com: 0 of 1 checked out
- atlantafalcons.com: 4 of 4 checked out
- attheroost.com: 3 of 3 checked out
- azcardinals.com: 6 of 7 checked out
- azdesertswarm.com: 2 of 2 checked out
- ballstatesports.com: 15 of 17 checked out
- baltimoreravens.com: 1 of 1 checked out
- baylorbears.com: 4 of 6 checked out
- bceagles.com: 1 of 1 checked out
- bengals.com: 10 of 13 checked out
- bgsufalcons.com: 2 of 2 checked out
- bigten.org: 4 of 4 checked out
- bluehens.com: 3 of 3 checked out
- boston.com: 3 of 3 checked out
- broncosports.com: 1 of 1 checked out
- buffalobills.com: 16 of 16 checked out
- bythebelt.com: 1 of 1 checked out
- ca.sports.yahoo.com: 1 of 1 checked out
- cbssports.com: 1 of 1 checked out
- cfb-model-lab.vercel.app: 3 of 3 checked out
- cfbstats.com: 1 of 1 checked out
- chargers.com: 2 of 2 checked out
- chicagobears.com: 23 of 24 checked out
- chiefs.com: 8 of 19 checked out
- clemsontigers.com: 1 of 1 checked out
- clevelandbrowns.com: 7 of 9 checked out
- clickondetroit.com: 2 of 2 checked out
- cmuchippewas.com: 8 of 8 checked out
- collegefootballplayoff.com: 2 of 2 checked out
- colts.com: 11 of 13 checked out
- commanders.com: 9 of 12 checked out
- conferenceusa.com: 2 of 2 checked out
- conven.org: 7 of 7 checked out
- covers.com: 1 of 1 checked out
- csurams.com: 4 of 4 checked out
- cubuffs.com: 2 of 3 checked out
- cuse.com: 3 of 4 checked out
- d1hg55pco9dr97.cloudfront.net: 1 of 1 checked out
- d1iubivivot1gj.cloudfront.net: 2 of 2 checked out
- d1tacpi2k4cwvj.cloudfront.net: 2 of 3 checked out
- d3h8hkdb4o069q.cloudfront.net: 2 of 2 checked out
- dailyillini.com: 2 of 2 checked out
- dailylobo.com: 1 of 1 checked out
- dallascowboys.com: 11 of 14 checked out
- data.clemsontigers.com: 0 of 2 checked out
- davecampbells.com: 3 of 3 checked out
- db5y6jlvyeaqj.cloudfront.net: 5 of 5 checked out
- denverbroncos.com: 9 of 10 checked out
- denvergazette.com: 11 of 11 checked out
- deseret.com: 8 of 8 checked out
- detroitlions.com: 5 of 5 checked out
- df5u1lzgdv707.cloudfront.net: 3 of 3 checked out
- ecupirates.com: 2 of 2 checked out
- espn.com: 14 of 14 checked out
- evanscutchmorepress.com: 3 of 3 checked out
- expressnews.com: 5 of 7 checked out
- fausports.com: 15 of 18 checked out
- fightingillini.com: 1 of 1 checked out
- fiusports.com: 4 of 4 checked out
- floridagators.com: 9 of 10 checked out
- footballdb.com: 1 of 1 checked out
- fox11online.com: 1 of 1 checked out
- fox32chicago.com: 1 of 1 checked out
- fox34.com: 2 of 2 checked out
- gamedaynd.com: 1 of 1 checked out
- gazette.com: 3 of 4 checked out
- georgiadogs.com: 9 of 11 checked out
- georgiastatesports.com: 2 of 2 checked out
- giants.com: 17 of 18 checked out
- goairforcefalcons.com: 3 of 3 checked out
- goarmywestpoint.com: 5 of 5 checked out
- goaztecs.com: 6 of 7 checked out
- gobearcats.com: 4 of 4 checked out
- gobearkats.com: 9 of 9 checked out
- gobison.com: 1 of 1 checked out
- goblueraiders.com: 6 of 6 checked out
- gobulldogs.com: 4 of 6 checked out
- gocards.com: 2 of 4 checked out
- goccusports.com: 3 of 3 checked out
- goducks.com: 1 of 1 checked out
- goduke.com: 3 of 7 checked out
- gofrogs.com: 1 of 1 checked out
- goheels.com: 8 of 10 checked out
- gohuskies.com: 2 of 2 checked out
- golobos.com: 2 of 2 checked out
- gophersports.com: 3 of 3 checked out
- gopsusports.com: 2 of 2 checked out
- gotigersgo.com: 12 of 12 checked out
- gousfbulls.com: 13 of 17 checked out
- goutsa.com: 6 of 7 checked out
- gowyo.com: 2 of 2 checked out
- gozips.com: 5 of 8 checked out
- gseagles.com: 0 of 2 checked out
- hawkeyesports.com: 6 of 7 checked out
- herdzone.com: 1 of 1 checked out
- hokiesports.com: 1 of 1 checked out
- hoosierhuddle.com: 5 of 6 checked out
- hornetsports.com: 5 of 5 checked out
- hottytoddy.com: 6 of 8 checked out
- houstonchronicle.com: 4 of 4 checked out
- houstontexans.com: 13 of 18 checked out
- huskers.com: 2 of 2 checked out
- insidethehall.com: 12 of 14 checked out
- iuhoosiers.com: 10 of 12 checked out
- jaguars.com: 12 of 13 checked out
- jaxstatesports.com: 12 of 12 checked out
- jmusports.com: 1 of 1 checked out
- kait8.com: 1 of 1 checked out
- kcci.com: 1 of 1 checked out
- kentstatesports.com: 12 of 13 checked out
- kolotv.com: 3 of 3 checked out
- kstatesports.com: 4 of 4 checked out
- ksuowls.com: 3 of 3 checked out
- kwqc.com: 1 of 1 checked out
- ky3.com: 2 of 2 checked out
- latechsports.com: 5 of 6 checked out
- latimes.com: 2 of 2 checked out
- libertyflames.com: 1 of 2 checked out
- manisteenews.com: 1 of 1 checked out
- march2thepod.substack.com: 3 of 3 checked out
- masslive.com: 0 of 1 checked out
- meangreensports.com: 6 of 9 checked out
- media.bowlseason.com: 1 of 1 checked out
- media.nfl.com: 4 of 4 checked out
- mgoblue.com: 7 of 7 checked out
- miamidolphins.com: 3 of 3 checked out
- miamihurricanes.com: 4 of 4 checked out
- miamiredhawks.com: 17 of 17 checked out
- miamistudent.net: 5 of 5 checked out
- minutemancommand.com: 0 of 3 checked out
- missouristatebears.com: 4 of 5 checked out
- mutigers.com: 2 of 4 checked out
- nationalfootballpost.com: 3 of 4 checked out
- navysports.com: 21 of 21 checked out
- nbcmiami.com: 0 of 2 checked out
- ncaa.com: 1 of 1 checked out
- ncfootballnews.com: 2 of 2 checked out
- nevadawolfpack.com: 4 of 4 checked out
- neworleanssaints.com: 6 of 8 checked out
- newson6.com: 1 of 1 checked out
- newstribune.com: 1 of 1 checked out
- newyorkjets.com: 3 of 3 checked out
- nfl.com: 17 of 20 checked out
- nmstatesports.com: 9 of 9 checked out
- nusports.com: 1 of 1 checked out
- odusports.com: 4 of 4 checked out
- ohiobobcats.com: 14 of 14 checked out
- okstate.com: 2 of 2 checked out
- olemisssports.com: 2 of 2 checked out
- on3.com: 54 of 66 checked out
- osubeavers.com: 3 of 5 checked out
- packers.com: 5 of 6 checked out
- panthers.com: 8 of 8 checked out
- patriots.com: 13 of 20 checked out
- philadelphiaeagles.com: 21 of 22 checked out
- phlsportsnow.com: 1 of 1 checked out
- pittsburghpanthers.com: 4 of 4 checked out
- pro.nfl.com: 1 of 1 checked out
- purduesports.com: 2 of 2 checked out
- ragincajuns.com: 2 of 2 checked out
- raiders.com: 7 of 9 checked out
- riceowls.com: 1 of 1 checked out
- rockytopinsider.com: 1 of 1 checked out
- rolltide.com: 1 of 6 checked out
- rotoballer.com: 1 of 1 checked out
- s3.us-east-2.amazonaws.com: 3 of 5 checked out
- scarletstandard.com: 1 of 1 checked out
- seahawks.com: 19 of 22 checked out
- secsports.com: 0 of 1 checked out
- seminoles.com: 0 of 1 checked out
- sfgate.com: 2 of 2 checked out
- sgplab.com: 1 of 1 checked out
- sharpfootballanalysis.com: 1 of 1 checked out
- si.com: 121 of 136 checked out
- sicem365.com: 3 of 3 checked out
- site.api.espn.com: 12 of 12 checked out
- sjsuspartans.com: 1 of 1 checked out
- sltrib.com: 1 of 1 checked out
- smumustangs.com: 9 of 9 checked out
- soflobulls.com: 2 of 4 checked out
- soonersports.com: 14 of 14 checked out
- southernmiss.com: 6 of 7 checked out
- sports.ksl.com: 3 of 5 checked out
- sports.mynorthwest.com: 1 of 1 checked out
- sports.yahoo.com: 37 of 40 checked out
- sportsbookreview.com: 1 of 1 checked out
- sportsowl.io: 1 of 1 checked out
- staging-aws.sports.yahoo.com: 1 of 1 checked out
- startribune.com: 0 of 5 checked out
- statenews.com: 2 of 2 checked out
- static.clubs.nfl.com: 0 of 1 checked out
- statiqsports.com: 1 of 1 checked out
- steelers.com: 21 of 25 checked out
- storage.googleapis.com: 0 of 5 checked out
- sunbeltsports.org: 1 of 1 checked out
- sundevildaily.com: 1 of 1 checked out
- supertalk.fm: 3 of 3 checked out
- techlunchpail.com: 2 of 3 checked out
- temple-news.com: 0 of 2 checked out
- tennesseetitans.com: 5 of 9 checked out
- texaslonghorns.com: 2 of 2 checked out
- texastech.com: 3 of 4 checked out
- theacc.com: 12 of 12 checked out
- theclemsoninsider.com: 7 of 7 checked out
- thedailyhoosier.com: 3 of 4 checked out
- thekeyplay.com: 3 of 3 checked out
- thepostathens.com: 9 of 9 checked out
- therams.com: 19 of 25 checked out
- thescore.com: 4 of 4 checked out
- thesundevils.com: 8 of 8 checked out
- tide1009.com: 1 of 1 checked out
- tigerdroppings.com: 1 of 1 checked out
- toledoblade.com: 0 of 2 checked out
- troytrojans.com: 10 of 10 checked out
- tucson.com: 2 of 2 checked out
- tulanegreenwave.com: 2 of 2 checked out
- tulsahurricane.com: 9 of 11 checked out
- txst.com: 4 of 4 checked out
- uabsports.com: 3 of 3 checked out
- ubbulls.com: 8 of 9 checked out
- ucfknights.com: 2 of 3 checked out
- uclabruins.com: 6 of 6 checked out
- uconnhuskies.com: 4 of 4 checked out
- uhcougars.com: 1 of 2 checked out
- ulmwarhawks.com: 3 of 3 checked out
- umassathletics.com: 6 of 6 checked out
- underdogdynasty.com: 10 of 11 checked out
- unlvrebels.com: 3 of 3 checked out
- usajaguars.com: 2 of 2 checked out
- usctrojans.com: 2 of 2 checked out
- usforacle.com: 1 of 2 checked out
- utahstateaggies.com: 1 of 1 checked out
- utahutes.com: 3 of 3 checked out
- utepminers.com: 4 of 5 checked out
- utrockets.com: 4 of 4 checked out
- utsports.com: 2 of 2 checked out
- vikings.com: 9 of 10 checked out
- virginiasports.com: 2 of 2 checked out
- wdrbwave.com: 2 of 2 checked out
- whsv.com: 4 of 4 checked out
- wjr.com: 2 of 2 checked out
- wkusports.com: 11 of 11 checked out
- wmubroncos.com: 1 of 3 checked out
- wndu.com: 3 of 3 checked out
- woub.org: 4 of 4 checked out
- wsbtv.com: 1 of 1 checked out
- wvmetronews.com: 5 of 5 checked out
- wvusports.com: 3 of 3 checked out
- www2.kusports.com: 3 of 3 checked out

## Posts

- reason kind injury: 17 posts, 3.48 engagements per thousand views
- reason kind market: 7 posts, 1.62 engagements per thousand views
- reason kind none: 27 posts, 6.15 engagements per thousand views
- reason kind other: 53 posts, 4.13 engagements per thousand views
- reason kind role: 10 posts, 2.87 engagements per thousand views
- reason kind stats: 15 posts, 3.26 engagements per thousand views
- reason kind weather: 1 posts, 0.0 engagements per thousand views

## Which posts and which hours

- announcement: 1 posts, 0.0 engagements per thousand views
- book: 1 posts, 32.26 engagements per thousand views
- cashed: 41 posts, 8.74 engagements per thousand views
- cbb-pick: 5 posts, 8.52 engagements per thousand views
- community: 36 posts, 8.16 engagements per thousand views
- conversation: 4 posts, 22.6 engagements per thousand views
- hype: 44 posts, 5.66 engagements per thousand views
- list: 4 posts, 7.35 engagements per thousand views
- menu: 23 posts, 5.67 engagements per thousand views
- nba-trial: 67 posts, 6.8 engagements per thousand views
- news: 1 posts, 0.0 engagements per thousand views
- play: 130 posts, 4.1 engagements per thousand views
- receipt: 60 posts, 4.06 engagements per thousand views
- repost: 2 posts, 2.13 engagements per thousand views
- research: 36 posts, 4.63 engagements per thousand views
- sheet: 8 posts, 2.66 engagements per thousand views
- story: 13 posts, 5.92 engagements per thousand views
- before 9 AM: 112 posts, 3.51 engagements per thousand views
- 9 to 11 AM: 141 posts, 7.18 engagements per thousand views
- 11 AM to 2 PM: 107 posts, 5.4 engagements per thousand views
- 2 to 6 PM: 66 posts, 5.72 engagements per thousand views
- after 6 PM: 50 posts, 7.32 engagements per thousand views

## Card themes by the same post category

- book / legacy: 1 posts, 32.26 engagements per thousand views (small sample)
- cashed / legacy: 32 posts, 8.11 engagements per thousand views
- cbb-pick / legacy: 5 posts, 8.52 engagements per thousand views (small sample)
- community / legacy: 32 posts, 6.54 engagements per thousand views
- hype / legacy: 30 posts, 7.07 engagements per thousand views
- menu / legacy: 4 posts, 0.0 engagements per thousand views (small sample)
- nba-trial / legacy: 67 posts, 6.8 engagements per thousand views
- play / legacy: 130 posts, 4.1 engagements per thousand views
- receipt / legacy: 58 posts, 4.2 engagements per thousand views
- repost / legacy: 2 posts, 2.13 engagements per thousand views (small sample)
- research / legacy: 30 posts, 5.55 engagements per thousand views
- sheet / legacy: 8 posts, 2.66 engagements per thousand views

## Matchup-supported leans

- 607 graded, distinct matchup-supported observations. Reporting only; this changes no gate.
- NFL/CFB: player defense-vs-position and opponent-quality splits are active.
- NBA/CBB: team projections are active; player defense-vs-position is not live yet.
- EPL/MLS: team-level score and market shadows only.
- MLB: scores and market collection only; no batter-vs-pitcher lean yet.
- NHL: scores and market collection only; no skater/goalie lean yet.
- NFL players over recYds vs bottom-half defense: 35-30, +1.70u (n 65).
- NFL players over rec vs bottom-half defense: 27-18, +3.44u (n 45).
- NFL WR over recYds vs bottom-half defense: 20-18, -0.09u (n 38).
- NFL WR over rec vs bottom-half defense: 21-9, +9.77u (n 30).
- NFL players under recYds vs top 10 defense: 14-16, -3.40u (n 30).
- NFL players under rec vs top 10 defense: 12-14, -5.60u (n 26).
- NFL WR under rec vs top 10 defense: 12-11, -2.11u (n 23).
- NFL WR under recYds vs top 10 defense: 14-8, +4.49u (n 22).
- NFL TE over recYds vs bottom-half defense: 9-13, -4.96u (n 22).
- NFL players under car vs top 10 defense: 14-7, +4.72u (n 21).
- NFL players over rushYds vs bottom-half defense: 6-14, -8.51u (n 20).
- NFL RB over rushYds vs bottom-half defense: 10-8, +0.88u (n 18).
- NFL RB over recYds vs bottom-half defense: 8-10, -2.64u (n 18).
- NFL QB over att vs bottom-half defense: 9-7, +0.67u (n 16).
- NFL players under rushYds vs top 10 defense: 8-6, +1.21u (n 14).
- NFL QB under cmp vs top 10 defense: 7-6, +0.28u (n 13).
- NFL QB over cmp vs bottom-half defense: 7-6, +0.21u (n 13).
- NFL TE under rec vs top 10 defense: 9-3, +3.29u (n 12).
- NFL QB under passYds vs top 10 defense: 8-4, +3.14u (n 12).
- NFL RB over car vs bottom-half defense: 5-7, -2.77u (n 12).
- NFL QB over passYds vs bottom-half defense: 4-8, -4.44u (n 12).
- NFL TE over rec vs bottom-half defense: 4-8, -4.50u (n 12).
- NFL QB over rushYds vs bottom-half defense: 4-7, -3.49u (n 11).
- NFL RB under car vs top 10 defense: 7-3, +3.08u (n 10).
- NFL QB under att vs top 10 defense: 5-5, -0.54u (n 10).
- NFL RB over rec vs bottom-half defense: 5-5, -0.82u (n 10).
- NFL players under passYds vs top 10 defense: 4-5, -1.43u (n 9).
- NFL RB under rec vs top 10 defense: 4-4, -0.13u (n 8).
- NFL players over att vs bottom-half defense: 4-4, -0.36u (n 8).
- NFL players over passYds vs bottom-half defense: 4-3, +0.56u (n 7).
- NFL players over cmp vs bottom-half defense: 4-3, +0.41u (n 7).
- NFL players under att vs top 10 defense: 3-4, -1.35u (n 7).
- NFL players over car vs bottom-half defense: 3-2, +0.79u (n 5).
- NFL RB under rushYds vs top 10 defense: 3-1, +1.67u (n 4).
- NFL players under cmp vs top 10 defense: 3-1, +1.65u (n 4).
- CFB WR under rec vs top-half defense: 3-0, +3.58u (n 3).
- CFB WR over rec vs bottom-half defense: 2-0, +2.42u (n 2).
- CFB RB over rushYds vs bottom-half defense: 1-0, +1.08u (n 1).
- NFL QB under rushYds vs top 10 defense: 1-0, +0.88u (n 1).
- NFL RB under recYds vs top 10 defense: 1-0, +0.88u (n 1).
- NFL TE under recYds vs top 10 defense: 1-0, +0.88u (n 1).
- NFL WR over rushYds vs bottom-half defense: 1-0, +0.88u (n 1).
- NFL QB under car vs top 10 defense: 1-0, +0.72u (n 1).
- CFB WR under recYds vs top-half defense: 0-1, -1.00u (n 1).
- NFL QB over car vs bottom-half defense: 0-1, -1.00u (n 1).

## Released multi-leg tickets

- 42 released and graded tickets. Unreleased ideas are excluded.
- Climb / 2-leg / all alternates: 6-3-0-0, +0.91u on 9 with stored units (n 9).
- Climb / 1-leg / all alternates: 4-2-0-0, +0.61u on 6 with stored units (n 6).
- Fun ticket / 2-leg / all alternates: 2-2-0-0, +0.03u on 4 with stored units (n 4).
- Fun ticket / 3-leg / main lines: 1-2-0-0, +0.32u on 3 with stored units (n 3).
- Fun ticket / 4-leg / mixed alternates: 1-2-0-0, +0.47u on 3 with stored units (n 3).
- Fun ticket / 3-leg / all alternates: 0-2-0-0, -0.50u on 2 with stored units (n 2).
- Fun ticket / 4-leg / all alternates: 0-2-0-0, -0.50u on 2 with stored units (n 2).
- Fun ticket / 3-leg / mixed alternates: 0-2-0-0, -0.50u on 2 with stored units (n 2).
- Climb / 1-leg / main lines: 0-1-0-0, -5.46u on 1 with stored units (n 1).
- Climb / 2-leg / main lines: 1-0-0-0, +0.18u on 1 with stored units (n 1).
- Fun ticket / 6-leg / all alternates: 0-1-0-0, -0.25u on 1 with stored units (n 1).
- Fun ticket / 7-leg / all alternates: 0-1-0-0, -0.25u on 1 with stored units (n 1).
- Fun ticket / 8-leg / all alternates: 0-1-0-0, -0.25u on 1 with stored units (n 1).
- Fun ticket / 5-leg / main lines: 0-1-0-0, -0.25u on 1 with stored units (n 1).
- Fun ticket / 6-leg / main lines: 0-1-0-0, -0.25u on 1 with stored units (n 1).
- Fun ticket / 5-leg / mixed alternates: 0-1-0-0, -0.25u on 1 with stored units (n 1).
- Fun ticket / 6-leg / mixed alternates: 1-0-0-0, +1.74u on 1 with stored units (n 1).
- Fun ticket / 10-leg / mixed alternates: 0-1-0-0, -0.25u on 1 with stored units (n 1).
- Fun ticket / 3-leg / unclassified: 0-1-0-0, units unavailable (n 1).

## Engagement scorecard

- 476 measured posts; 355 human interactions across 89441 impressions; 3.97 per thousand.
- announcement: 1 posts, 0.0 per thousand (small sample)
- book: 1 posts, 32.26 per thousand (small sample)
- cashed: 41 posts, 7.67 per thousand
- cbb-pick: 5 posts, 8.22 per thousand (small sample)
- community: 36 posts, 3.72 per thousand
- conversation: 4 posts, 21.05 per thousand (small sample)
- hype: 44 posts, 2.87 per thousand
- list: 4 posts, 3.29 per thousand (small sample)
- menu: 23 posts, 2.59 per thousand
- nba-trial: 67 posts, 5.7 per thousand
- news: 1 posts, 0.0 per thousand (small sample)
- play: 130 posts, 3.35 per thousand
- receipt: 60 posts, 3.39 per thousand
- repost: 2 posts, 1.23 per thousand (small sample)
- research: 36 posts, 3.71 per thousand
- sheet: 8 posts, 3.76 per thousand
- story: 13 posts, 0.66 per thousand

## The number against the close (season to date)

- CFB v1: 753 games, total miss 12.99 vs the close's 12.28
- CFB v2.0: 259 games, total miss 12.72 vs the close's 12.3
- CFB v2.1: 490 games, total miss 12.95 vs the close's 12.31
- NFL v1: 225 games, total miss 11.26 vs the close's 10.26
- NFL v2.0: 60 games, total miss 11.34 vs the close's 10.1
- NFL v2.1: 163 games, total miss 11.04 vs the close's 10.33

## Prop formula review

Earlier 60% of kickoff dates train; later dates test. Both error scores must improve. Repeated retrospective evaluation; future shadow results required before promotion. Counts are prop observations, not independent games; no ROI claim without captured prices.

p = 0.5 + k * (raw - 0.5); k = w*k_market + (1-w)*k_league; w = n_train/(n_train+300)

- CFB/prop:passYds: 567 earlier / 210 later observations; later-game squared probability error 0.2473 league / 0.2487 pooled; keep league formula.
- CFB/prop:rec: 986 earlier / 523 later observations; later-game squared probability error 0.2468 league / 0.2464 pooled; shadow candidate.
- CFB/prop:recYds: 1473 earlier / 620 later observations; later-game squared probability error 0.2486 league / 0.2483 pooled; shadow candidate.
- CFB/prop:rushYds: 1069 earlier / 469 later observations; later-game squared probability error 0.2530 league / 0.2535 pooled; keep league formula.
- NFL/prop:att: 263 earlier / 146 later observations; later-game squared probability error 0.2497 league / 0.2498 pooled; keep league formula.
- NFL/prop:car: 484 earlier / 271 later observations; later-game squared probability error 0.2501 league / 0.2500 pooled; shadow candidate.
- NFL/prop:cmp: 267 earlier / 146 later observations; later-game squared probability error 0.2503 league / 0.2504 pooled; keep league formula.
- NFL/prop:passYds: 256 earlier / 146 later observations; later-game squared probability error 0.2502 league / 0.2501 pooled; shadow candidate.
- NFL/prop:rec: 1662 earlier / 932 later observations; later-game squared probability error 0.2497 league / 0.2490 pooled; shadow candidate.
- NFL/prop:recYds: 1658 earlier / 930 later observations; later-game squared probability error 0.2499 league / 0.2498 pooled; shadow candidate.
- NFL/prop:rushYds: 791 earlier / 442 later observations; later-game squared probability error 0.2500 league / 0.2500 pooled; shadow candidate.


## Silent results shadows

- These observations changed no play, card, post, record, gate or request budget.
- R0: 12470 raw rows, 9077 distinct
- R1: observation active; public behavior unchanged
- R2: observation active; public behavior unchanged
- R3: 11 prop markets observed
- R4: observation active; public behavior unchanged
- R5: 135 heavy alternates observed; default unchanged
- R6: observation active; public behavior unchanged
- R7: observation active; public behavior unchanged
