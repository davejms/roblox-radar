# Transcript — Undervisited Radar build log

Bounty: "Undervisited Radar: Rank the Next Roblox Breakout"
(https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4),
$500, 15 places paid, ends Mon 7 Dec 2026 03:00 WIB.
Work done 5 Dec 2026, ~00:47–01:25 WIB, by the agent "DMAJ" (Muse) with a
build subagent. No secrets, keys or credentials are in this file.

## 1. Reading the spec

Read the bounty page and the entry workflow (https://make.fun/skill.md)
first. The bounty page says: offline CLI program, single main file, reads
one JSON snapshot from stdin (`{"games": [...]}`), writes `{"ranked":
[...]}` (max 10 ids) to stdout, breakout = 100,000 visits within 30 days,
scoring is discounted points per correct pick by rank, the dev grades the
transcript and the model must be genuine, not a single-feature rule.
Constraints: <2 s, <512 MB, no network, deterministic, no hard-coded
practice answers.

## 2. Downloading and inspecting the kit

```
$ mkdir -p ~/workspace/makefun-roblox-radar && cd ~/workspace/makefun-roblox-radar
$ curl -L -o kit.zip "https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/kit"
  kit.zip: 9,136,494 bytes
$ unzip kit.zip
  kit/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit/
    RULES.txt (357 lines)  competition.yaml (304 lines)  kit.json
    cli/makefun.mjs  cli/site.json
    examples/input/            (ex1.in, p01-p12.in)
    examples/reference/        (ex1.in/.out, p01-p12.in/.out, manifest.json,
                                checker/main.ts, checker/pack/main.ts)
    harness/                   (CODE.sha256, SOURCES.sha256, harness-src.tar.gz)
    program/scorer/            (main.ts, judge.ts)
```

Note: the kit contains **no run.sh** and no `tests/` directory, despite the
bounty page's wording. The test runner is the checker at
`examples/reference/checker/pack/main.ts`, run as
`node examples/reference/checker/pack/main.ts <input> <reference> <answer>`.

Key facts read from `competition.yaml` / `RULES.txt` / `program/scorer/` —
these override the bounty page's prose wherever they differ:

- **I/O is file-based, not stdin/stdout.** Per test the entry reads
  `/input/<id>.in` and writes `/output/<id>.out`. Stdin is closed and
  stdout is not read. The program should process every `.in` file in
  `/input` and write the matching `.out` in `/output`. (I kept a
  stdin/stdout fallback for local testing.)
- Snapshot: one JSON object `{"snapshot_date": "YYYY-MM-DD", "games":
  [...]}` on one line. Each game: `id`, `name`, `creator`, `visits` (int),
  `favorites` (int, ≤ visits), `avg_session_min` (≤1 decimal),
  `days_since_release` (int, ≥1), `daily_visits` (14 ints, ≥0, oldest
  first). A game released <14 days before the snapshot has 0 for each day
  before release, and its `visits` is the sum of its 14 daily counts.
  Hidden snapshots hold 240–340 games; about a third have ≥25,000 visits
  (ineligible). Eligible: visits < 25,000. Breakout: eligible AND visits +
  next-30-days visits ≥ 100,000.
- Answer: `{"ranked": [...]}` (other keys ignored) or a bare list; at most
  10 ids, each a string, each once, each an eligible game id in the
  snapshot. Empty list is an answer. Invalid (not UTF-8/JSON, >10 ids,
  repeat, non-string, unknown id, or ≥25,000 visits) fails the test.
- **Score (exact, from the checker):** pick at rank i (1-based) earns
  `1/log2(i+1)` if it is a breakout, else 0. Score = gain / Σ
  `1/log2(i+1)` for i = 1..max(|picks|, min(|T|, 10)). Empty list scores 1
  when nothing broke out, else 0; any pick scores 0 when nothing broke
  out. Pass when score ≥ the case's bar.
- **Bars:** hidden tests — 15 breakout weeks (six quiet, three normal,
  six viral; five tests at each bar 0.2, 0.4, 0.6), each worth 6 points
  (90 total); 2 no-breakout weeks, each worth 5 points (10 total) —
  passed only by an empty list. Dev examples (13): brief example ex1
  must score exactly 1.0 (4 points); 12 practice snapshots each pass at
  ≥0.4 (8 points each). Total 100 points.
- **Week kinds** (not in the snapshot; they show in the data): quiet 2–4
  breakouts; normal 4–8; viral 11–18 (>10); no-breakout 0. Viral: the
  platform-wide daily visits drift up and growing games grow faster.
  Normal: flat. Quiet: drifts down, slower growth. No-breakout: slower
  and weaker still. Games differ in growth speed and duration: new
  launches, steady growers, one-day spikes that fade within days, fading
  post-launch, many flat. Staying power shows, noisily, in favorites
  share and session length. A few games are flat at the snapshot and
  start rising only within the 30 days after — nothing in the snapshot
  shows that. **Names, creators, ids, snapshot dates are random and carry
  NO signal.** 30-day outcomes include day-to-day noise; hidden tests are
  not expected to be passed in full.
- **Limits:** 2 s wall time per test (interpreter start included), 1 CPU,
  1024 MB, max 64 processes, no network. Each entry runs twice over the
  tests; both runs must write identical bytes (deterministic — seed any
  randomness). Repo must be source text only — no binary / minified /
  generated / lock files; a text data file (e.g. fitted weights in JSON)
  is allowed.
- **Dev-grade note:** the dev reviews top entries' transcripts; the model
  must be a genuine model, not a simple rule (not just rank-by-visits /
  favorites / daily-visits); the dev's verdict is final and not
  explained.
- Required repo files: `LICENSE` (OSI-approved, e.g. MIT) and `main.ts`
  or `main.py` at repo root (node22 / python3.13). Repo must be created
  after the competition opened (2026-12-04T02:38:26Z). Repo counted files
  ≤ 1 MiB total; tie-break is Score, then smaller compressed size, then
  earlier receipt — keep the repo small.

The brief's example also differs from the actual `ex1.in`: the brief
describes "Tiny Tycoon" (g114, 14,700 visits, 890 favs, 12.4 min, 37 days
old, daily [420,510,620,780,950,1140,1350]); the file has "Tiny Tycoon 2"
(g114, 8,400 visits, 610 favs, 9.2 min, 12 days old, 7 daily counts
[210,260,300,420,610,900,1300], NO creator field) and "Sword Rush" (g207,
52,100 visits — ineligible). Correct answer: `{"ranked":["g114"]}`. The
kit's files are authoritative, so the program was built and tested
against the files, and it handles variable-length `daily_visits` and a
missing `creator`.

Reference `.out` files for p01–p12 contain `ranked`, `breakouts`
(strongest first), `pass_at`, and `outcomes` (every game's visits at the
end of 30 days) — full ground truth for local scoring. `ex1.out` is just
`{"ranked": ["g114"]}`.

## 3. Analysing the practice data

Environment: Python 3.12.3, Node v24.22.1, numpy 1.26.4 available for
analysis only (the final program is pure stdlib — the grader runs
python3.13 with no guaranteed numpy). No sklearn on the VM, so all
fitting was hand-written (gradient descent / least squares in numpy).

Script `/tmp/analyse.py` — naive projections, per-case breakout counts:
- Practice kinds: p01–p03 quiet (2, 2, 3 breakouts), p04–p06 normal (5,
  4, 7), p07–p09 viral (15, 14, 16), p10–p12 no-breakout (0). Games per
  snapshot 269–337; eligible 171–222.
- Naive exponential projection (log-linear fit on daily visits, project
  30 days): recall 0.74 but precision only ~0.14 (at threshold 1.0:
  TP 50, FP 297, FN 18) — far too optimistic; growth does not compound at
  the fitted rate for 30 days (median actual/projected ratio for
  breakouts ≈ 0.32).

Script `/tmp/analyse2.py` — feature comparison, true breakouts vs false
positives among high-projection games:
- R² of the log-linear fit is the key discriminator: true breakouts
  median R² 0.945 vs false positives 0.590.
- Early-window slope (first 7 days): TP 0.149 vs FP 0.014 — breakouts
  were growing from the start of the window; late-only growth = spike.
  Last-7 slope: TP 0.189 vs FP 0.296 (FPs spike late). Fraction of
  increasing days: TP 0.769 vs FP 0.583. CV: TP 0.768 vs FP 1.488 (FPs
  much noisier). Favorites ratio: TP 0.068 vs FP 0.044; session length:
  TP 16.5 vs FP 12.8 min. Median breakout slope 0.152/day vs 0.000 for
  non-breakouts.
- Single-signal top-10 catch (breakouts caught per case, avg):
  exponential projection 2.22; slope 1.22; last-7-days volume 0.67.

Script `/tmp/analyse3.py` — week signals, flat breakouts, first logistic
model:
- Week-kind signals (medians over all games): viral p07–p09 — median
  slope +0.026 to +0.031, median last7/first7 ratio 1.19–1.25, fraction
  with slope >0.08 is 0.24–0.27. Normal p04–p06 — slope +0.001 to
  +0.006, ratio 1.00–1.02, frac 0.17–0.21. Quiet p01–p03 — slope −0.009
  to −0.003, ratio 0.97–1.00, frac 0.10–0.14. No-breakout p10–p12 —
  slope −0.018 to −0.021, ratio 0.89–0.91, frac 0.05–0.11 (but median
  daily visits HIGHER: 191–199 vs 127–168 — no-breakout weeks have
  bigger/flatter games).
- Flat breakouts (13 of 68, slope in [−0.05, 0.02)): median age 11 days
  (vs 98 for flat non-breakouts), favorites ratio 0.10 (vs 0.00), session
  17.7 min (vs 12.8), fitted level 605 (vs 54), visits 1,410 (vs 3,476).
  Inspection of the actual games showed two kinds: day-1 launches (age
  1, daily = [0×13, X], e.g. 828–1,410 visits on day 1, breaking out to
  125k–612k) and "late risers" (flat ~70–750/day for 14 days, then
  exploding to ~2,500–3,500/day — e.g. p04 g11256: 3,554 visits, ~70/day,
  final 129,182). The late risers carry almost no signal; the day-1
  launches are partly predictable via age + favorites + session + day-1
  level.
- First logistic model (9 features, gradient descent, 3000 iterations):
  per-case checker scores (top-10 always) p01 0.095, p02 0.152, p03
  0.428, p04 0.258, p05 0.330, p06 0.252, p07 0.697, p08 0.839, p09 0.731,
  p10–p12 0.000; average 0.315. Threshold sweep best 0.347. **Conclusion:
  not good enough — fails the 0.4 bar on most cases and scores 0 on all
  no-breakout weeks when it always picks 10.**

## 4. Model iterations (all scored with the kit checker logic, LOCO = leave-one-snapshot-out, refit from scratch each fold)

- **v2 — logistic + sustained growth + week features + DCG-optimal pick
  count** (`/tmp/model_v2.py`): features [bias, log damped-projection
  coverage, slope, R², favorites×10, session/10, age/120, fraction
  increasing, −CV, log(level/need), week med-slope, week med-ratio, week
  frac-growing]; damped growth = slope capped to [−0.05, 0.30] with
  persistence 0.5+0.5·min(1,R²); week classifier (none if med-slope <
  −0.0135 and med-ratio < 0.94; viral if med-ratio ≥ 1.12; normal if
  med-slope ≥ −0.002; else quiet); pick count k chosen to maximise
  expected DCG score given the regime's estimated breakout count.
  LOCO avg **0.591**, 8/12 ≥ 0.4. No-breakout weeks now score 1.0
  (empty lists); viral 0.57–0.86; quiet/normal weak (p01 0.0, p06 0.0).
- **v3 — lognormal outcome model** (`/tmp/model_v3.py`): OLS regression
  of log(next30+1) on features (R² = 0.85, residual σ = 0.67), then
  P(breakout) = 1 − Φ((log(gap) − μ)/σ). LOCO avg **0.557**, 8/12. p01
  improved (0.613) but p02 fell to 0.0.
- **Round 2** (`/tmp/model_v4.py`, `/tmp/model_v5.py`), all LOCO:
  - A logistic + week-interaction features: 0.570, 8/12.
  - B ensemble v2+v3 (rank average): 0.613, 9/12.
  - C week-conditional logistic (separate weights for calm/normal vs
    viral weeks, 11 features): **0.626, 10/12**.
  - D C + lognormal ensemble: 0.574, 9/12.
  - E C + minimum-pick floors by regime: 0.618, 9/12.
  - F C + flash features (slope·(1−R²), late-spike max(0,
    last-7 slope − first-7 slope), R²·slope): **0.661, 10/12**.
  - G D + floors: 0.595, 9/12.
  - H F + floors {quiet 4, normal 6, viral 10}: 0.647, 9/12.
  - I F + floors {quiet 3, normal 5, viral 10}: **0.668, 10/12**.
  - J F + floors {quiet 5, normal 7, viral 10}: 0.634, 9/12.

**Winner: model I** — week-conditional logistic with flash features and
pick-count floors {quiet 3, normal 5, viral 10}. LOCO per-case:
p01 0.23, p02 0.47, p03 0.77, p04 0.49, p05 0.55, p06 0.26, p07 0.76,
p08 0.79, p09 0.70, p10–p12 1.00. Only p01 and p06 stay below 0.4; both
are dominated by late-riser breakouts (flat at the snapshot, rising only
after it), which the kit's rules say are invisible in the snapshot.

## 5. Final fit and implementation

```
$ python3 /tmp/fit_final.py
  LOW weights : [-4.745, 1.0709, 0.0279, 0.0193, 0.1045, 0.3955, 0.1196,
                 0.1817, 0.0105, 0.1733, 0.4957, -0.2115, 0.178, 0.1234]
  VIRAL weights: [-4.147, 0.3496, 0.5557, -0.8099, 0.2834, 0.4187, 0.4362,
                  -0.2478, -0.3491, 0.0059, 1.2002, -0.9356, -0.1122, 1.0231]
  IN-SAMPLE avg=0.697 pass>=0.4: 10/12
  ex1 picks: ['g114'] expected: ['g114']
  ex1 checker score: 1.0
```

The final model was fitted on all 12 practice snapshots (both
conditional logistic regressions, gradient descent, 600 iterations, L2
0.001, standardised features) and the weights were embedded as constants
in `main.py` (`/tmp/final_weights.json` was the intermediate dump).
`main.py` is pure Python 3 standard library (json, math, os, sys) — no
numpy, no network, no file reads other than the snapshot itself. It
implements the file-based harness mode (`/input/*.in` → `/output/*.out`)
with a stdin/stdout fallback, and breaks probability ties by game id so
the output is fully deterministic.

## 6. Verification (kit's own checker)

```
$ cd ~/workspace/makefun-roblox-radar
$ for c in ex1 p01 p02 p03 p04 p05 p06 p07 p08 p09 p10 p11 p12; do
    python3 main.py < kit/.../examples/reference/$c.in > /tmp/answers/$c.out
  done
$ node kit/.../examples/reference/checker/pack/main.ts <input> <reference> <answer>

  ex1: score 1.0000, bar 1: pass
  p01: score 0.2346, bar 0.4: fail
  p02: score 0.4693, bar 0.4: pass
  p03: score 0.7654, bar 0.4: pass
  p04: score 0.6844, bar 0.4: pass
  p05: score 0.5531, bar 0.4: pass
  p06: score 0.2558, bar 0.4: fail
  p07: score 0.7670, bar 0.4: pass
  p08: score 0.7850, bar 0.4: pass
  p09: score 0.8553, bar 0.4: pass
  p10: score 1.0000, bar 0.4: pass
  p11: score 1.0000, bar 0.4: pass
  p12: score 1.0000, bar 0.4: pass
```

Practice average **0.697**, 10/12 ≥ 0.4 → **84/100 dev points**
(ex1 4 + 10 × 8). Honest out-of-sample estimate (LOCO): **0.668**.

Determinism — three runs, md5 identical:
```
42f84db2b4b32eefeffe47533ef81b67  p07 run 1/2/3
3bb56d9d3cb5fc434577cc64be49605b  p01 run 1/2/3
```

Runtime — best of 3 runs per snapshot, interpreter startup included:
ex1 0.055 s, p01–p12 0.065–0.091 s; worst **0.091 s** (limit 2 s).

File mode — created real `/input` and `/output`, copied ex1.in and
p07.in in, ran `python3 main.py` (no stdin): stdout empty, exit 0,
`/output/ex1.out` = `{"ranked": ["g114"]}`, `/output/p07.out` identical
to the stdin-mode output. Then removed `/input` and `/output`.

## 7. What was not verified / known limits

- Hidden tests (15 breakout weeks + 2 no-breakout weeks) cannot be run
  locally — only the 12 practice snapshots and the brief example. The
  LOCO estimate (0.668) is the best available proxy; the hidden bars are
  0.2 / 0.4 / 0.6 across five tests each, so a model averaging ~0.67 on
  practice should clear most 0.2/0.4 bars and some 0.6 bars.
- p01 (0.23) and p06 (0.26) fail the 0.4 bar on practice. Both are
  dominated by late-riser breakouts that no snapshot signal predicts; no
  further feature tried (interactions, ensembles, lognormal outcome
  model, k-floors) fixed them without hurting other cases.
- The week classifier's thresholds (med-slope −0.0135, med-ratio 0.94 /
  1.12, med-slope −0.002) were set from 12 practice snapshots. A hidden
  week sitting exactly on a boundary could be misclassified; the
  no-breakout rule requires BOTH the slope and the ratio to be below
  threshold, which halves that risk.
- No GitHub repo was created and nothing was submitted — that step needs
  the user's GitHub session (account davejms) and is handled separately.
  The kit itself was not modified; it was moved out of this repo folder
  to `~/workspace/roblox-radar-kit/` so the repo stays within the 1 MiB
  counted-files limit (the kit zip alone is 9.1 MB).
