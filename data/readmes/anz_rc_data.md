# ANZ RC Data: Player Ratings of the ANZ Regional Championships

**Source:** https://github.com/AlejandroFuentePinero/anz-rc-data
**Live app:** https://www.anzrcdata.com

## What it is

The players and the competitive scene of the Australian and New Zealand Magic: The Gathering Regional Championships (RCs), told from every RC's standings and pairings: who plays, how they finish, how they fare against each other. It covers all 13 RCs run under the ANZMTG Super Series organiser on Melee, from Cycle 1 (Sydney, November 2022) to Cycle 13 (Sydney, October 2026), across Pioneer, Standard and Modern: 907 players and 8,140 rated matches. Built over 21 and 22 November 2026.

**The second community data project, after 7PH Graph.** 7PH Graph serves a casual highlander playgroup; this serves the competitive RC scene Alejandro plays in himself. He finished 9th of 233 at the Sydney RC in October 2026, which is Cycle 13 in this data. The site is free to use with no account, no ads and no cookies. The source repository is public on GitHub but has no licence, so it is **not open source**: the code is visible, not licensed for reuse. Ratings follow the MTG Elo Project (mtgeloproject.net), credited on every page. Corrections and data issues come back by email or Discord (`alejandrofp92`).

## What it does

Three surfaces:

- **Overview**, all tables and no plots: each RC's Winner and Runner-up, its field size with a bar to scale, and its field by experience (first RC, 2nd to 3rd, 4th to 7th, 8th and later); what it takes to make Top 8 at each RC (the best and worst Swiss record in the Top 8, and how many players on that worst record made it); the Top 8 rate by how many RCs a player has played; and the players who played every RC.
- **Leaderboard:** the top 50 eligible players by Elo rating, in All formats or in Pioneer, Standard or Modern. A player must have played 3 RCs to be ranked (3 in a format to be ranked in it), which ranks 301 players overall. Top 8s, Finals and win rate sit beside the rating.
- **Player card:** one player's RCs, finishes, matches and rating over the cycles, plus Compare Players: up to three other players beside them, each with a head-to-head record ("Never met" when they have not) and every match between them, with both players' decks linked to their Melee decklists.

## How it works

```sh
anzrc-fetch         # download standings, pairings and decklists from Melee into the repo
anzrc-fetch-mtgelo  # download the MTG Elo Project's record of the same RCs, the test oracle
anzrc-build         # replay every RC from Cycle 1 and write the site's data bundle
anzrc-measure       # write the measurements the rating constants are set from
anzrc-serve         # serve the built site, recording its own visits
```

After a new RC, one script fetches what is not stored yet, rebuilds the whole bundle from Cycle 1, runs the tests and lists what changed. With no new RC the rebuild comes out byte for byte the same, which is how it was shown to reproduce.

## Key engineering decisions

- **It ranks differently from 7PH Graph, on purpose (ADR 0001).** 7PH Graph ranks pilots on their normalised finish because its source publishes only final standings. The RCs publish every pairing and result, so here a plain Elo rating replaces a finish-based score: everyone starts at 1500, every played match moves both ratings by its result, and beating a strong player counts for more than beating a weak one. Each match is a data point, about ten per player per RC where a finish gives one; a finish-based score would also have one observation for the 446 of 907 players who played a single RC. A Glicko-style rating with its own uncertainty term was rejected as less familiar to the community. Finishes are kept for what they describe (Top 8s, Finals, Best Finish, Typical Finish), never for rank. Intentional draws and byes move no rating, played draws count as half a win, and there is no decay for inactivity.

- **Constants set by measurement, not assumed.** K is not taken on faith: the MTG Elo Project's 36 stays unless another value predicts each later RC's matches, from the ratings before it, better by more than two standard errors. K = 40 scored lowest (log loss 0.68686 against 0.68687, a difference of 0.00001 with a standard error of 0.00011): a tie, so 36 stays, and every K from 16 to 64 lies within 0.0017. Each per-format rating had to beat the 50-50 baseline on its own later RCs to ship, since each format has only 4 or 5 RCs; all three did, by more than two standard errors.

- **Ranking uncertainty measured and ruled, in the open.** Across 1,000 resamples of each RC's matches, replayed in order, only about 5 (5.1) of the observed top 10 stay in the top 10, and the leader's 90% rank interval runs from 1 to about 25. The measurement is recorded in the ADR and the repo's measurements file. Alejandro ruled on 21 November 2026 that the rendered Leaderboard shows the rank alone, without a "rank could be" column. This is a measured instability and a deliberate presentation call, stated openly, not a hidden caveat. The eligibility cutoff of 3 RCs was checked the same way: stability barely moves between 2, 3 and 4 RCs (5.14, 5.14 and 5.21 of 10) while the ranked field shrinks from 461 to 301 to 220 players.

- **Faithfulness graded against an oracle.** The MTG Elo Project's public record of the same 13 RCs (16,378 player-match rows) is fetched and held as the test oracle. Given each match's two ratings before it and its result, K = 36 on the standard scale reproduces every one of their ratings after it within their two-decimal rounding, and a K of 35 or 37 misses. Every match they rate is rated here with the same result, and each person there is one player here, with each exception (two Cycle 1 matches where Melee names the other winner, three people they file under two names) listed in the test. The check also produced owner rulings, among them where a 0-0-3 counts as an intentional draw (the last two Swiss rounds at tables 1 to 8, as the MTG Elo Project draws the line) rather than a played draw.

- **An independent replay that shares no code.** A second implementation of every rating was written blind, from the raw Melee files and the written rules alone, by a review that never saw the build. A test holds the shipped data bundle to it, so a change to K, the scale, the order of RCs or rounds, or which matches count cannot pass unnoticed.

- **A deploy is not done at HTTP 200.** The deploy script refuses a checkout whose shipped files no commit holds, uploads them as one commit so the Space restarts once, and ends by rendering every page in headless Chrome at the published address and from the local build: the text a reader sees must match. The lesson came from 7PH Graph, whose custom domain once answered 200 with a page that could not fetch its data.

- **It counts its own use without tracking anyone.** The Hub's analytics have no dates and no API, and a DNS-only domain means Cloudflare sees nothing, so the small server records each visit to a private storage bucket mounted into the Space. Nothing a visitor downloads changes for it: no script, no cookie, no outside request.

## Deployment

A Hugging Face Space with protected visibility (the running site is public, the Space's files are not) at www.anzrcdata.com, with the bare domain redirected through Cloudflare. The Space uses the Gradio SDK but no Gradio UI: it starts a small Starlette server that serves the built static site exactly as built, every file with `Cache-Control: no-cache` so a deploy never leaves visitors on stale data.

## Stack and discipline

Python 3.12 · requests · Starlette · uvicorn · pytest · headless Chrome · `uv` · Hugging Face Spaces · Cloudflare.

The repo carries one architecture decision record (the ranking method), a domain glossary (`CONTEXT.md`) that the site and the code both speak, a measurements file the constants are set from, and 97 tests, including the MTG Elo Project oracle and the independent replay.

## Licence and attribution

No licence: the source is public on GitHub but not open source. Data comes from Melee (melee.gg), the platform the RCs are run on. Ratings follow the MTG Elo Project (mtgeloproject.net). Unofficial, and not affiliated with Melee, the ANZMTG Super Series or Wizards of the Coast.

Contact for corrections or data issues: alejandrofuentepinero@gmail.com, or Discord `alejandrofp92`.
