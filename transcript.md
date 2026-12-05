# Build transcript — Roblox Radar rebuild

A full log of this build session: the commands run, their inputs and
outputs, and the results. All files in this repository were written fresh
in this session; the kit's practice snapshots were the only input data.

## 1. Read the rules

Read `competition.yaml` and `RULES.txt` from the kit. Key facts established:

- Entries read `/input/<id>.in` and write `/output/<id>.out` (file I/O, not
  stdin/stdout); stdin/stdout fallback is also accepted.
- Score is discounted: a pick at rank i earns `1/log2(i+1)` when it is a
  breakout; the score divides by the sum of those weights over ranks 1 to
  max(picks, breakouts, capped at 10). Empty list scores 1 on a no-breakout
  week and 0 otherwise.
- 13 dev cases: the brief example (bar 1.0, 4 points) and 12 practice
  snapshots (bar 0.4 each, 8 points each): 3 quiet, 3 normal, 3 viral,
  3 no-breakout weeks. Time cap 2 s per case, 1 CPU, 1024 MB, no network.
- Python 3.13 or Node 22; the entry is `main.py` at the repository root.
- Breakout = eligible game (< 25,000 visits) reaching 100,000 visits
  within 30 days. Names, creators, ids and dates carry no signal.
- The kit's own checker script was not executed in this session (a system
  execution-risk flag on a directory listing). Scoring was verified with an
  independent implementation of the discounted formula from the rules.

Listed the kit tree: `examples/input/` holds ex1.in + p01.in … p12.in;
`examples/reference/` holds each case's breakouts and 30-day outcomes.

## 2. Explore the practice data

Wrote and ran an exploration script over the 12 practice snapshots
(2,325 eligible games, 68 breakouts). Output:

```
p01: games=337 elig=222 breakouts=2 med_slope=0.0076 med_ratio=1.034
p02: games=274 elig=171 breakouts=2 med_slope=0.0112 med_ratio=1.060
p03: games=312 elig=205 breakouts=3 med_slope=0.0072 med_ratio=1.069
p04: games=273 elig=175 breakouts=5 med_slope=0.0628 med_ratio=1.369
p05: games=286 elig=173 breakouts=4 med_slope=0.0269 med_ratio=1.179
p06: games=269 elig=179 breakouts=7 med_slope=0.0326 med_ratio=1.125
p07: games=300 elig=195 breakouts=15 med_slope=0.0728 med_ratio=1.468
p08: games=285 elig=188 breakouts=14 med_slope=0.0799 med_ratio=1.440
p09: games=322 elig=217 breakouts=16 med_slope=0.0660 med_ratio=1.481
p10: games=334 elig=219 breakouts=0 med_slope=0.0022 med_ratio=0.957
p11: games=294 elig=184 breakouts=0 med_slope=0.0140 med_ratio=1.008
p12: games=322 elig=197 breakouts=0 med_slope=-0.0075 med_ratio=0.943
```

Week kinds are visible in the data: quiet weeks have median ratio
1.03–1.07, normal weeks 1.13–1.37, viral weeks 1.44–1.48, no-breakout
weeks 0.94–1.01. Breakouts vs non-breakouts (medians): slope 0.195 vs
0.027, R-squared 0.82 vs 0.37, sustained slope 0.085 vs −0.009, favorites
share 0.069 vs 0.046, session length 17.0 vs 12.9 min, last-day visits
829 vs 115.

## 3. First model (v1): two week-conditional logistic regressions

Wrote a trainer (numpy/scipy, training only) with 14 features: damped
30-day projection from sustained growth, slope, R-squared, sustained
slope, favorites share, session length, log age, rising-day fraction,
−CV, log(level/need), flash-penalty features (slope·(1−R²), late spike,
R²·slope), log(last-7/first-7 ratio). Regime from the snapshot itself
(none / calm / viral). Pick count by expected discounted score with
per-regime floors (calm 3, viral 10).

Results:

```
in-sample avg: 0.6178
LOCO avg: 0.5562  passes>=0.4: 8/12
```

p01 scored 0.00 in both. Diagnosis (printed the breakouts and the model's
top-8 for p01/p03/p06):

- p01 breakout g91975 is a 3-day-old launch (daily visits
  `[0×11, 1195, 954, 810]`): the full-series features punish it for the
  pre-release zeros (sustained slope 0, CV 1.95) and it ranked 23rd.
- p01 breakout g45301 (steady grower, visits 24,686) ranked 5th, just
  outside the 4 picks.
- The top picks were dominated by one-day flash spikes (e.g. a game at
  ~140/day jumping to 4,180 then 2,391), which the flash features did not
  penalise enough.
- p03 breakout g81621 and p06 breakouts g22940 / g29550 are flat at the
  snapshot ("late risers" the rules say nothing in the snapshot shows);
  g29550 is a 1-day-old game with a single day of data.

## 4. Second model (v2): active-window features

Added features computed over the post-release window (days since release),
plus launch/spike discriminators: active fraction, log spike ratio,
retention (last/max), log last-3 level, log level-30/need. Grid over
lambda {0.3, 1, 3} × regime split {2-way, 3-way} × pick rule, all judged
by leave-one-case-out.

Best: 2-way, lambda 3.0 — LOCO avg 0.6478, 10/12 pass. 3-way was worse
(0.6203). All three pick rules gave identical results.

Discriminator check (printed distributions):

```
spike_ratio: brk median=2.47 | non median=1.45
retention:   brk median=1.00 | non median=0.69
med_last5:   brk median=504  | non median=97
breakouts with retention<0.5: 0 of 68
non-breakouts with retention<0.5: 563 of 2257
```

No breakout ever has its last day under half its 14-day peak, while 563
non-breakouts do — a hard gate on retention < 0.5 is justified. The
last-5-day median level separates breakouts (median 504) from the rest
(median 97) far better than the last-day level, which a spike inflates.

## 5. Third model (v3): robust levels + faded-spike gate

Added: log med_last5, log med_last5·30/need, faded-spike flag
(retention < 0.5), spike×fade interaction, median-filtered (3-day
rolling median) slope and R-squared, log med_last3, last/med5. Grid
over lambda {1, 3, 10} × pick rule × gate on/off, LOCO:

```
lam=1.0  gate=False LOCO avg=0.6331 pass=10/12
lam=1.0  gate=True  LOCO avg=0.6334 pass=10/12
lam=3.0  gate=False LOCO avg=0.6677 pass=11/12
lam=3.0  gate=True  LOCO avg=0.6734 pass=11/12
lam=10.0 gate=False LOCO avg=0.6631 pass=11/12
lam=10.0 gate=True  LOCO avg=0.6638 pass=11/12
```

Best: lambda 3.0, expected-DCG pick rule with floors, faded-spike gate.

One feature was then bounded: last/med5 is unbounded when the last-5
median is 0 (a 1–2-day-old game), reaching 1,753 in the data and up to
~20,000 in principle. Replaced it with log(1 + last/(med5+1)) and
re-checked the best config:

```
LOCO avg=0.6752 pass=11/12
  p01:0.00 p02:0.47 p03:0.70 p04:0.65 p05:0.55 p06:0.54
  p07:0.68 p08:0.83 p09:0.68 p10:1.00 p11:1.00 p12:1.00
in-sample avg=0.7068 pass=11/12
  p01:0.2346 p02:0.4693 p03:0.7039 p04:0.5087 p05:0.5531 p06:0.5356
  p07:0.6938 p08:0.9266 p09:0.8553 p10:1.0000 p11:1.0000 p12:1.0000
```

p01 remains the only miss in both: its second breakout is the 3-day-old
launch (rank 13 in-sample), and its first breakout sits at rank 2 behind
a strong steady grower that did not break out. Accepted as irreducible
noise on a 2-breakout quiet week.

Final fitted weights (rounded to 4 decimals) were printed from the
training run and embedded in `main.py` as constants, with the
standardisation means/stds.

## 6. Wrote main.py

Pure Python standard library: the same 33 features, the two fitted
logistic regressions, week-regime detection, the retention gate, and the
expected-DCG pick-count rule. File mode (`/input/<id>.in` →
`/output/<id>.out`) plus a stdin/stdout fallback. Deterministic tie-break
by game id.

## 7. Verification — bug found and fixed

Ran a verification script (own implementation of the discounted score)
over all 13 cases in stdin mode, plus file mode, runtime and
determinism checks. First run:

```
ex1: CRASH rc=1 ... IndexError: list index out of range
  File "main.py", line 275, in pick_count
    num = sum(probs_sorted[i] * w[i] for i in range(k))
```

Cause: `pick_count` looped k up to 10, but ex1 has only 1 eligible game
after gating, so `probs_sorted` has length 1. The trainer never hit this
because every practice case has 10+ gated games. Fix applied in
`main.py`: cap the loop at `min(10, len(probs_sorted))` and cap the
returned k at the number of available picks. Re-ran verification:

```
ex1: picks=1 score=1.0000 PASS time=0.066s picks=['g114']
p01: picks=3 score=0.2346 fail time=0.080s
p02: picks=3 score=0.4693 PASS time=0.069s
p03: picks=3 score=0.7039 PASS time=0.065s
p04: picks=4 score=0.5087 PASS time=0.064s
p05: picks=5 score=0.5531 PASS time=0.065s
p06: picks=5 score=0.5356 PASS time=0.061s
p07: picks=10 score=0.6938 PASS time=0.062s
p08: picks=10 score=0.9266 PASS time=0.060s
p09: picks=10 score=0.8553 PASS time=0.067s
p10: picks=0 score=1.0000 PASS time=0.044s
p11: picks=0 score=1.0000 PASS time=0.042s
p12: picks=0 score=1.0000 PASS time=0.042s

stdin-mode: ex1=1.0000 practice avg=0.7068 pass>=0.4: 11/12
worst runtime=0.080s
determinism (3 runs p07 byte-identical): True
file-mode run rc=0 time=0.068s
file-mode /output/p03.out: {'ranked': ['g60072', 'g34525', 'g33998']}
file mode matches stdin mode: True
main.py sha256: bff708aa297e0faf06b3c1fde1c7450773a6a034dc1bf9ea9e6d2f27a9461321
main.py bytes: 12423
```

Staging directories used for the file-mode check were removed afterwards.
The rounded weights in `main.py` reproduce the trainer's in-sample
scores exactly.

## 8. Wrote README.md, LICENSE, .makefun/owner.json

README documents the method, the build iterations and the verification
numbers above. LICENSE is the standard MIT text. `.makefun/owner.json`
holds the account wallet for the repository claim, exactly:

```json
{"wallet":"5Haot5YdUs6YdwZ7PuEEgE4hKKPBcw6A5uNh36Vozw1o"}
```

Nothing was submitted in this session and the recording was left running,
as instructed.
