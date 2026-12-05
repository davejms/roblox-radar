# Undervisited Radar — Rank the Next Roblox Breakout

`main.py` reads one JSON snapshot of Roblox game records and writes a ranked
shortlist of at most 10 game ids expected to pass 100,000 total visits
within the 30 days after the snapshot.

## How it works

1. **Week regime.** The snapshot's median log-slope and median
   last-half/first-half daily-visits ratio over eligible games reveal the
   week kind. A week where nothing broke out is slow and weak on both
   (median ratio below 1.02 and median slope below 0.02) and gets an empty
   list. A viral week (median ratio at or above 1.40) uses the viral model;
   every other week uses the calm model.
2. **Per-game score.** Each eligible game (under 25,000 visits) is scored
   by a logistic regression over 33 features of its 14 daily visit counts:
   a damped 30-day projection from its sustained growth rate, log-linear
   slope and R-squared, sustained (half-by-half) slope, favorites share,
   session length, log age, fraction of rising days, variability, current
   level against the visits still needed, flash-spike penalties (a one-day
   spike that fades, a last day far below the peak), and robust levels
   (medians of the last 3 and 5 days, median-filtered trend). Features are
   computed over the post-release window, so a new launch is not punished
   for the zeros before its release day.
3. **Pick count.** The number of picks maximises the expected discounted
   score, with a floor of 3 picks in a calm week and 10 in a viral week.
   Games whose last day is under half their 14-day peak (a faded spike)
   are never picked: no breakout in the practice data ever looked like
   that.

## How it was built and verified

The two regressions were fitted on the kit's 12 public practice snapshots
(2,325 eligible games, 68 breakouts) with L2-regularised logistic
regression (lambda 3.0), standardised on the practice data. The design was
reached by iterating on the data: an early version scored 0.56
leave-one-case-out; adding active-window (post-release) features and
spike-vs-launch discriminators (spike ratio, retention, robust last-5-day
median level) raised it to 0.68.

Validation (scores use the competition's discounted formula,
1/log2(rank+1), bars 1.0 for the example and 0.4 for practice cases):

- Brief example: **1.0000** (exactly `["g114"]`).
- Practice snapshots, in-sample: average **0.7068**, 11 of 12 at or above
  0.4 (p01 0.2346, p02 0.4693, p03 0.7039, p04 0.5087, p05 0.5531,
  p06 0.5356, p07 0.6938, p08 0.9266, p09 0.8553, p10 1.0000, p11 1.0000,
  p12 1.0000).
- Leave-one-case-out (refit without each case): average **0.6752**, 11 of
  12 at or above 0.4. The one miss in both is p01, a 2-breakout quiet week
  whose second breakout is a 3-day-old launch with only 3 days of history.
- Runtime: worst 0.08 s per snapshot (cap 2 s). Determinism: byte-identical
  output over repeated runs. File mode (`/input/<id>.in` →
  `/output/<id>.out`) and stdin/stdout fallback both verified and agree.

Pure Python standard library, offline, deterministic (ties break by game
id), no network, no randomness. Names, creators and ids carry no signal
and are never used.

## Usage

The grader mounts one case at `/input/<id>.in` and reads the answer from
`/output/<id>.out`:

```
python3 main.py
```

With no `/input` case present, it reads the snapshot from stdin and writes
`{"ranked": [...]}` to stdout.
