# Undervisited Radar: Rank the Next Roblox Breakout

Entry for the make.fun bounty
["Undervisited Radar: Rank the Next Roblox Breakout"](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
($500, ends 7 Dec 2026). A single-file program that reads one snapshot of
Roblox games and ranks the 10 most likely to reach 100,000 total visits
within 30 days.

## Run

```bash
python3 main.py < snapshot.json        # one snapshot on stdin
```

Prints exactly one line to stdout:

```json
{"ranked": ["g114", "..."]}
```

In the competition harness the program instead reads every `/input/<id>.in`
and writes `/output/<id>.out` (stdin is closed there, so nothing is read
from it and nothing is written to stdout). Pure Python 3 standard library,
no network, no dependencies, deterministic.

## Model

A game breaks out when its next-30-days visits close the gap to 100k.
Whether it does depends on four things, all read off the snapshot itself:

1. **Growth projection** — a 30-day projection of daily visits from the
   *sustained* growth rate (the slower of the first-7 and last-7 day
   log-slopes), shrunk toward zero when the log-linear fit is noisy
   (low R²). A late spike that only exists in the last few days does not
   project 30 days forward; steady growth does.
2. **Consistency** — R² of the log-linear trend, the fraction of rising
   days, and the coefficient of variation. A "flash" grower (high slope,
   low R²) is penalised; consistent growth is rewarded.
3. **Age and level** — days since release, and the fitted current daily
   level versus the daily visits still needed, on average, to close the
   gap in 30 days. Young, high-engagement flat games (released 1–3 days
   ago, high favorites share, long sessions) are a real breakout type
   that trend alone cannot see.
4. **Staying power** — favorites/visits and average session length. The
   kit's own notes say staying power "shows, noisily, in its share of
   visits that became favorites and in its session length" — and the
   practice data confirms it: breakouts have a median favorites share of
   ~6.8% vs ~4.4% for non-breakouts, and 16.5 vs 12.8 minutes sessions.

The model is **two logistic regressions** (gradient descent, 600
iterations), one for calm/normal weeks and one for viral weeks, because
the base rate and the meaning of a fast grower change with the
platform-wide regime. The regime is detected from the snapshot itself
(median log-slope and median last-7/first-7 ratio over all games), so no
outside information is used. Names, creators and game ids carry no signal
and are never used.

**How many to emit** is chosen to maximise the expected discounted score:
expected gain is Σ pᵢ / log₂(i+1) over the picks, the denominator is the
ideal gain over max(k, estimated breakouts) ranks, with the estimated
breakout count coming from the week regime (quiet ~2–3, normal ~5,
viral ~14) and a per-regime minimum pick count (3 / 5 / 10). In a week
classified as no-breakout (platform-wide median slope < −0.0135 **and**
median last-7/first-7 ratio < 0.94 — everything shrinking) the answer is
the empty list, which is the only way to score on a no-breakout week.

Weights were fitted on the 12 practice snapshots only (2,325 games, 68
breakouts). The full fitting log, including the iterations that did not
work, is in `transcript.md`.

## Results (kit's own checker)

| case | score | bar | result |
|------|-------|-----|--------|
| ex1 (brief example) | 1.0000 | 1.0 | pass |
| p01 | 0.2346 | 0.4 | fail |
| p02 | 0.4693 | 0.4 | pass |
| p03 | 0.7654 | 0.4 | pass |
| p04 | 0.6844 | 0.4 | pass |
| p05 | 0.5531 | 0.4 | pass |
| p06 | 0.2558 | 0.4 | fail |
| p07 | 0.7670 | 0.4 | pass |
| p08 | 0.7850 | 0.4 | pass |
| p09 | 0.8553 | 0.4 | pass |
| p10 | 1.0000 | 0.4 | pass |
| p11 | 1.0000 | 0.4 | pass |
| p12 | 1.0000 | 0.4 | pass |

Practice average **0.697** (10/12 ≥ 0.4; 84/100 dev points). The honest
out-of-sample estimate — leave-one-snapshot-out, refitting from scratch
each time — is **0.668** (10/12 ≥ 0.4). The two misses, p01 and p06, are
dominated by "late risers": games that are flat at the snapshot and only
start rising inside the 30 days after it. The kit's rules say that
pattern is invisible in the snapshot, and the practice data agrees — a
handful of breakouts per week are simply unpredictable from any signal
in the snapshot.

Runtime: worst 0.091 s per snapshot including interpreter startup (limit
2 s). Output is byte-identical across repeated runs.

## Files

- `main.py` — the entry (single file, pure stdlib)
- `transcript.md` — the full build log
- `README.md` — this file
- `LICENSE` — MIT
