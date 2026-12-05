#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one JSON snapshot of Roblox games and writes the 10 game ids most
likely to reach 100,000 total visits within 30 days of the snapshot date.

I/O
---
Harness mode (used by the competition): if a directory /input exists and
contains *.in files, every file is processed and the answer for <id>.in is
written to /output/<id>.out as {"ranked": [...]}.  Stdin is closed in that
mode, so nothing is read from it and nothing is written to stdout.

Local mode: read one snapshot JSON from stdin and write {"ranked": [...]}
to stdout (a single line, nothing else).

The program is offline, deterministic (same input -> byte-identical output)
and pure Python 3 standard library (no numpy, no network, no file reads
other than the snapshot itself).

Model
-----
A game breaks out when its next-30-days visits close the gap to 100k.
Whether it does depends on (a) how fast its daily visits are growing,
(b) whether that growth is *consistent* rather than a one-day spike that
fades, (c) how long it has already been growing, and (d) its staying
power (favorites share, session length).  The model is two logistic
regressions fitted by gradient descent on the 12 practice snapshots
(2,325 games, 68 breakouts), one for calm/normal weeks and one for viral
weeks, because the base rate and the meaning of a fast grower change with
the platform-wide regime.  The week regime is read off the snapshot
itself (median log-slope and median last-7/first-7 ratio over all games),
so no information from outside the snapshot is used.

Features per game (14, all computed from the snapshot):
  1  bias
  2  cov        log of (30-day damped-growth projection / visits still
                needed to reach 100k).  The projection uses the *sustained*
                growth rate (min of the first-7 and last-7 day log-slopes),
                shrunk toward zero when the log-linear fit is noisy (low
                R^2): flash growth that only exists in the last few days
                does not project 30 days forward.
  3  slope      log-linear slope of daily visits over the game's active
                window (days since release, capped at the 14-day window)
  4  r2         R^2 of that log-linear fit (consistency of the trend)
  5  sustained  min(first-7 slope, last-7 slope): growth that held up in
                both halves of the window, not a late spike
  6  fav        favorites / visits * 10 (staying power)
  7  sess       avg_session_min / 10 (staying power)
  8  log(age+1)/5   days since release
  9  inc        fraction of days with rising visits
 10  -cv        minus the coefficient of variation of daily visits
 11  log(level/need)  fitted current daily level vs the daily visits
                needed, on average, to close the gap in 30 days
 12  flash      slope * (1 - r2): fast growth with a bad fit is a spike
                that fades, and is penalised
 13  late spike max(0, last-7 slope - first-7 slope)
 14  r2 * slope consistent growth

Selection
---------
Games are ranked by predicted breakout probability.  How many to emit is
chosen to maximise the expected discounted score: for a pick count k the
expected gain is sum over ranks of p_i / log2(i+1) and the denominator is
the ideal gain over max(k, estimated number of breakouts) ranks, where the
estimated number of breakouts comes from the week regime (quiet ~2-3,
normal ~5, viral ~14).  A minimum pick count per regime (quiet 3, normal
5, viral 10) guards against an over-confident model emitting too few
picks in a week where breakouts are plentiful.  In a week classified as
no-breakout (platform-wide median slope < -0.0135 AND median last-7 /
first-7 ratio < 0.94 -- every game is shrinking), the answer is the empty
list, which is the only way to score on a no-breakout week.

Weights below were fitted on the 12 practice snapshots only.  Nothing in
this program is specific to any game, id, name or snapshot: names, creators
and ids carry no signal and are never used.
"""

import json
import math
import os
import sys

# --------------------------------------------------------------------------
# Fitted weights: logistic regression, gradient descent, 600 iterations,
# L2 0.001, features standardised with the mu/sd below.
# Fit on the 12 practice snapshots (quiet+normal weeks -> "low" model,
# viral weeks -> "viral" model).  See transcript.md for the fitting log.
# --------------------------------------------------------------------------
MODELS = {
    # calm / normal weeks (practice p01-p06)
    "low": {
        "w": [-4.744961786661412, 1.0708621948023143, 0.027854957030950988,
              0.019304629570737784, 0.1045445305091425, 0.39545536754290883,
              0.11958049930640215, 0.18168783038176184, 0.010508491865817754,
              0.17329921627999975, 0.495723555457492, -0.21146126017645864,
              0.17800633906572813, 0.12339547774565332],
        "mu": [0.0, -3.3301972931933466, 0.011387301661427924,
               0.39597353280244174, -0.024784886176647182, 0.5232714312323703,
               1.3978399999999986, 0.7341299475109395, 0.44610027256693874,
               -0.7480416785807767, -3.336174057785173, 0.006683465180162983,
               0.20293011566617633, 0.004703836481264938],
        "sd": [1.0, 1.8012538533369802, 0.09631368152734468,
               0.35551512607683905, 0.08662444283595103, 0.29955105726642495,
               0.7756627280805313, 0.3041573510026806, 0.18783531706158413,
               0.8225574050627189, 1.5633382764688584, 0.03306565543815187,
               0.3948648815406541, 0.07840577956909657],
    },
    # viral weeks (practice p07-p09)
    "viral": {
        "w": [-4.147041673322079, 0.34958934981231443, 0.5557314928155915,
              -0.8099043749406056, 0.2833970395757485, 0.41865854451760043,
              0.43623490740645376, -0.24778023295751064, -0.34912018986376064,
              0.005874681015901894, 1.2002246450362193, -0.9356153827717337,
              -0.11217665792433833, 1.0230980064987134],
        "mu": [0.0, -2.7927013833895757, 0.056579229481154826,
               0.48494626776444677, 0.013151807269306886, 0.5174842228405386,
               1.3493499999999998, 0.7299368247932013, 0.5154591473341473,
               -0.7516791845352776, -3.302294802611433, 0.015777591276585477,
               0.17903227856366483, 0.04080163820456941],
        "sd": [1.0, 2.2431694791311223, 0.09848412688833647,
               0.334837107970427, 0.10284134149381788, 0.2914432058844375,
               0.7437087764485949, 0.2852713704141842, 0.20510233501488973,
               0.7471053031735996, 1.588890626828684, 0.03339794591322284,
               0.37172570632565133, 0.0840372694087477],
    },
}

# Rank weights 1/log2(i+1) for i = 1..10 (the checker's discount).
RANK_W = [1.0 / math.log2(i + 2) for i in range(10)]

# Minimum picks per week regime (estimated breakouts: quiet 2.5, normal 5,
# viral 14).  Keyed by the estimated-breakout value classify_week returns.
FLOORS = {2.5: 3, 5: 5, 14: 10}

TARGET = 100000
MAX_VISITS = 25000  # games at/above this are ineligible


def log_slope(seg):
    """Slope of a least-squares line through log(daily+1) vs day index."""
    n = len(seg)
    if n < 2:
        return 0.0
    xs = list(range(n))
    ys = [math.log(x + 1.0) for x in seg]
    mx = sum(xs) / n
    my = sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den


def game_features(game):
    """All 14 model features for one game, from the snapshot only."""
    dv = game["daily_visits"]
    n = len(dv)
    age = game["days_since_release"]
    visits = game["visits"]

    # Active window: days since release, capped at the 14-day window.
    if age < n:
        act = dv[n - min(age, n):]
    else:
        act = dv[:]

    slope = log_slope(act)

    # R^2 of the log-linear fit and the fitted level at the last day.
    m = len(act)
    if m >= 2:
        xs = list(range(m))
        ys = [math.log(x + 1.0) for x in act]
        mx = sum(xs) / m
        my = sum(ys) / m
        ss_tot = sum((y - my) ** 2 for y in ys)
        ss_res = sum((y - (my + slope * (x - mx))) ** 2 for x, y in zip(xs, ys))
        r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
        level = math.exp(my + slope * (m - 1 - mx))
    elif m == 1:
        r2 = 0.0
        level = float(act[0]) + 1.0
    else:
        r2 = 0.0
        level = 0.0

    last7 = sum(dv[-7:]) / 7.0
    first7 = sum(dv[:7]) / 7.0
    mean = sum(dv) / n if n else 0.0
    s_last7 = log_slope(dv[-7:])
    s_first7 = log_slope(dv[:7])
    sustained = min(s_first7, s_last7)
    inc = (sum(1 for i in range(1, len(act)) if act[i] > act[i - 1])
           / max(1, len(act) - 1))
    if mean:
        var = sum((x - mean) ** 2 for x in dv) / n
        cv = math.sqrt(var) / mean
    else:
        cv = 0.0

    # Damped 30-day projection: sustained growth, shrunk when the fit is
    # noisy, then the log ratio of projection to the visits still needed.
    gap = TARGET - visits
    need = gap / 30.0
    geff = max(-0.05, min(sustained, 0.30)) * (0.4 + 0.6 * max(0.0, min(1.0, r2)))
    if geff > 0.002:
        proj30 = level * ((1.0 + geff) ** 30 - 1.0) / geff * (1.0 + geff)
    elif geff < -0.002:
        proj30 = level * (1.0 - (1.0 + geff) ** 30) / (-geff) * (1.0 + geff)
    else:
        proj30 = level * 30.0
    cov = math.log(max(1e-9, proj30 / max(1.0, gap)))

    fav = game["favorites"] / max(1, visits)
    sess = game.get("avg_session_min", 0.0) or 0.0

    return {
        "id": game["id"],
        "visits": visits,
        "slope": slope,
        "r2": r2,
        "sustained": sustained,
        "fav": fav,
        "sess": sess,
        "age": age,
        "inc": inc,
        "cv": cv,
        "level": level,
        "need": need,
        "cov": cov,
        "s_last7": s_last7,
        "s_first7": s_first7,
        "last7": last7,
        "first7": first7,
    }


def week_features(rows):
    """Platform-wide regime signals, read off the snapshot itself."""
    slopes = sorted(r["slope"] for r in rows)
    ratios = sorted(
        r["last7"] / r["first7"] if r["first7"] > 0 else 1.0 for r in rows
    )
    n = len(rows)
    med_slope = slopes[n // 2] if n % 2 else (slopes[n // 2 - 1] + slopes[n // 2]) / 2.0
    med_ratio = ratios[n // 2] if n % 2 else (ratios[n // 2 - 1] + ratios[n // 2]) / 2.0
    frac = sum(1 for r in rows if r["slope"] > 0.08) / n if n else 0.0
    return {"med_slope": med_slope, "med_ratio": med_ratio, "frac": frac}


def classify_week(wf):
    """Estimated number of breakouts in this snapshot's week.

    0    = no-breakout week (everything shrinking) -> answer []
    2.5  = quiet week, ~2-3 breakouts
    5    = normal week, ~4-8 breakouts
    14   = viral week, ~11-18 breakouts
    """
    if wf["med_slope"] < -0.0135 and wf["med_ratio"] < 0.94:
        return 0
    if wf["med_ratio"] >= 1.12:
        return 14
    if wf["med_slope"] >= -0.002:
        return 5
    return 2.5


def feature_vector(f):
    """The 14 features in the order the fitted weights expect."""
    return [
        1.0,
        f["cov"],
        f["slope"],
        f["r2"],
        f["sustained"],
        f["fav"] * 10.0,
        f["sess"] / 10.0,
        math.log(f["age"] + 1) / 5.0,
        f["inc"],
        -f["cv"],
        math.log(max(1.0, f["level"]) / max(1.0, f["need"])),
        f["slope"] * (1.0 - f["r2"]),
        max(0.0, f["s_last7"] - f["s_first7"]),
        f["r2"] * f["slope"],
    ]


def predict_probability(f, model):
    x = feature_vector(f)
    z = 0.0
    for xi, wi, mui, sdi in zip(x, model["w"], model["mu"], model["sd"]):
        z += ((xi - mui) / sdi) * wi
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def choose_k(probs, est_breakouts):
    """Pick count maximising the expected discounted score.

    Expected gain for k picks is sum(p_i * RANK_W[i]); the denominator is
    the ideal gain over max(k, est_breakouts) ranks.  A per-regime floor
    stops an over-confident model from emitting too few picks when
    breakouts are plentiful.
    """
    if est_breakouts == 0:
        return 0
    floor = FLOORS.get(est_breakouts, 0)
    best_k = 0
    best_score = 0.0
    cum = 0.0
    for k in range(1, 11):
        if k - 1 < len(probs):
            cum += probs[k - 1] * RANK_W[k - 1]
        den = sum(RANK_W[:max(k, min(int(round(est_breakouts)), 10))])
        score = cum / den if den else 0.0
        if score > best_score:
            best_score = score
            best_k = k
    return max(best_k, floor)


def rank_snapshot(snapshot):
    """Return the ranked list of game ids for one snapshot dict."""
    games = snapshot.get("games", [])
    if not games:
        return []
    rows = [game_features(g) for g in games]
    wf = week_features(rows)
    est = classify_week(wf)
    if est == 0:
        return []
    model = MODELS["viral"] if est == 14 else MODELS["low"]
    scored = []
    for f in rows:
        if f["visits"] >= MAX_VISITS:
            continue  # ineligible: already at/above 25,000 visits
        scored.append((predict_probability(f, model), f["id"]))
    # Highest probability first; game id breaks ties (deterministic).
    scored.sort(key=lambda t: (-t[0], t[1]))
    probs = [p for p, _ in scored]
    k = choose_k(probs, est)
    return [gid for _, gid in scored[:k]]


def main():
    input_dir = "/input"
    output_dir = "/output"
    if os.path.isdir(input_dir):
        in_files = sorted(
            fn for fn in os.listdir(input_dir) if fn.endswith(".in")
        )
        if in_files:
            os.makedirs(output_dir, exist_ok=True)
            for fn in in_files:
                with open(os.path.join(input_dir, fn), "r", encoding="utf-8") as fh:
                    snapshot = json.load(fh)
                ranked = rank_snapshot(snapshot)
                out_path = os.path.join(output_dir, fn[:-3] + ".out")
                with open(out_path, "w", encoding="utf-8") as fh:
                    json.dump({"ranked": ranked}, fh)
                    fh.write("\n")
            return
    # Local mode: one snapshot on stdin, one answer on stdout.
    snapshot = json.load(sys.stdin)
    ranked = rank_snapshot(snapshot)
    sys.stdout.write(json.dumps({"ranked": ranked}) + "\n")


if __name__ == "__main__":
    main()
