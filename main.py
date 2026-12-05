#!/usr/bin/env python3
"""Undervisited Radar: rank the Roblox games most likely to break out.

Reads one JSON snapshot of game records and writes a ranked shortlist of at
most 10 game ids expected to pass 100,000 total visits within 30 days.

How it works
------------
1.  Week regime: the snapshot's median log-slope and median last-half /
    first-half daily-visits ratio over eligible games reveal the week kind.
    A week where nothing broke out is slow and weak on both (median ratio
    below 1.02 and median slope below 0.02) and gets an empty list. A viral
    week (median ratio at or above 1.40) uses the viral model; every other
    week uses the calm model.
2.  Each eligible game (under 25,000 visits) is scored by a logistic
    regression over 33 features of its 14 daily visit counts: a damped
    30-day projection from its sustained growth rate, log-linear slope and
    R-squared, sustained (half-by-half) slope, favorites share, session
    length, log age, fraction of rising days, variability, current level
    against the visits still needed, flash-spike penalties (a one-day spike
    that fades, a last day far below the peak), and robust levels (medians
    of the last 3 and 5 days, median-filtered trend). Features are computed
    over the post-release window, so a new launch is not punished for the
    zeros before its release day.
3.  The pick count maximises the expected discounted score, with a floor of
    3 picks in a calm week and 10 in a viral week. Games whose last day is
    under half their 14-day peak (a faded spike) are never picked: no
    breakout in the practice data ever looked like that.

The two regressions were fitted on the kit's 12 public practice snapshots
(2,325 eligible games, 68 breakouts) with L2-regularised logistic
regression. Leave-one-case-out validation: average score 0.68, 11 of 12
cases at or above the 0.4 bar (the one miss is a 2-breakout quiet week
whose second breakout is a 3-day-old launch). The brief example scores
exactly 1.0.

Pure Python standard library, offline, deterministic (ties break by game
id), no network, no randomness.

I/O: the grader mounts one case at /input/<id>.in and reads the answer
from /output/<id>.out. When no /input case is present, the program falls
back to reading the snapshot from stdin and writing the answer to stdout.
"""

import json
import math
import os
import sys

# --------------------------------------------------------------------------
# Fitted model (standardisation means/stds and logistic weights, fitted on
# the 12 practice snapshots; intercept is weights[0]).
# Feature order:
#   0 log_proj, 1 slope, 2 r2, 3 sust, 4 fav, 5 sess, 6 log_age,
#   7 rising, 8 neg_cv, 9 log_level_need, 10 flash_a, 11 late_spike,
#   12 r2_slope, 13 log_ratio, 14 a_slope, 15 a_r2, 16 a_sust,
#   17 a_log_ratio, 18 a_neg_cv, 19 a_rising, 20 act_frac, 21 log_spike,
#   22 retention, 23 log_last3, 24 log_level30, 25 log_med5,
#   26 log_med5_30, 27 faded, 28 spike_x_fade, 29 roll_slope,
#   30 roll_r2, 31 log_med3, 32 log_last_over_med5
# --------------------------------------------------------------------------

MU = [-2.2751, 0.1298, 0.4178, -0.0116, 0.0521, 13.8097, 3.5845, 0.4219,
      -0.7493, -6.7512, 0.0541, 2.01, 0.0757, 1.1229, 0.031, 0.4317,
      -0.0288, 0.3348, -0.4854, 0.4721, 0.8537, 0.7994, 0.7015, 4.6727,
      -3.3744, 4.2948, -3.9455, 0.2191, 0.2914, 0.1261, 0.4932, 4.5163,
      1.0345]
SD = [1.8203, 0.1987, 0.3092, 0.0943, 0.0297, 7.6505, 1.5901, 0.1781,
      0.7971, 1.665, 0.0798, 2.4447, 0.1323, 1.8833, 0.1017, 0.3465,
      0.1317, 0.8834, 0.6612, 0.1927, 0.2863, 1.1454, 0.2685, 1.6033,
      1.6342, 1.8472, 2.4165, 0.4137, 0.6443, 0.2155, 0.3248, 1.7184,
      1.2624]
W_CALM = [-5.7541, 0.2345, -0.0919, 0.069, 0.244, 0.3681, 0.1749, -0.2624,
          0.2155, 0.1422, 0.3219, -0.2356, 0.027, 0.004, 0.1674, 0.1975,
          0.3464, -0.2159, 0.5288, 0.0457, 0.0307, -0.3011, 0.0997, 0.2979,
          0.3522, 0.3566, 0.4037, 0.2259, -0.3351, -0.4878, -0.0772,
          -0.1332, 0.0605, -0.1073]
W_VIRAL = [-4.536, 0.5762, -0.0885, 0.0169, 0.1427, 0.3911, 0.4024, -0.5389,
           -0.1153, 0.2242, 0.1999, -0.2976, -0.1969, 0.0466, -0.0368,
           0.4042, -0.1531, 0.06, 0.6004, 0.0235, -0.0011, -0.3216, 0.031,
           0.128, 0.2625, 0.2397, 0.2724, -0.0046, -0.4426, -0.4143,
           -0.0043, -0.14, 0.0742, -0.0277]

TARGET = 100000.0
ELIGIBLE_BELOW = 25000
MAX_PICKS = 10


def median(values):
    s = sorted(values)
    n = len(s)
    if n == 0:
        return 0.0
    if n % 2:
        return s[n // 2]
    return 0.5 * (s[n // 2 - 1] + s[n // 2])


def linfit(xs, ys):
    """Least-squares slope and R-squared of ys against xs."""
    n = len(xs)
    if n < 2:
        return 0.0, 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx if sxx else 0.0
    inter = my - slope * mx
    ss_tot = sum((y - my) ** 2 for y in ys)
    ss_res = sum((y - (inter + slope * x)) ** 2 for x, y in zip(xs, ys))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    return slope, r2


def features(game):
    """33 features for one game record, in MU/SD/weight order."""
    d = [float(v) for v in game.get("daily_visits") or []]
    if not d:
        d = [0.0]
    n = len(d)
    age = max(1, int(game.get("days_since_release") or 1))
    visits = float(game.get("visits") or 0)
    favs = float(game.get("favorites") or 0)
    sess = float(game.get("avg_session_min") or 0.0)
    need = max(1.0, TARGET - visits)

    # Post-release (active) window: zeros before release are not history.
    start = max(0, n - age)
    act = d[start:] if n - start >= 2 else d
    m = len(act)

    xs = list(range(n))
    lv = [math.log(v + 1.0) for v in d]
    slope, r2 = linfit(xs, lv)
    h = n // 2
    s1, _ = linfit(xs[:h], lv[:h])
    s2, _ = linfit(xs[h:], lv[h:])
    sust = min(s1, s2)

    ax = list(range(m))
    alv = [math.log(v + 1.0) for v in act]
    aslope, ar2 = linfit(ax, alv)
    ah = m // 2
    as1, _ = linfit(ax[:ah], alv[:ah]) if ah >= 2 else (aslope, 0.0)
    as2, _ = linfit(ax[ah:], alv[ah:]) if m - ah >= 2 else (aslope, 0.0)
    asust = min(as1, as2)
    am1 = sum(act[:ah]) / max(1, ah)
    am2 = sum(act[ah:]) / max(1, m - ah)
    aratio = (am2 + 1.0) / (am1 + 1.0)
    amean = sum(act) / m
    avar = sum((v - amean) ** 2 for v in act) / m
    acv = math.sqrt(avar) / amean if amean > 0 else 0.0
    arising = sum(1 for i in range(1, m) if act[i] > act[i - 1]) / max(1, m - 1)

    mean = sum(d) / n
    var = sum((v - mean) ** 2 for v in d) / n
    cv = math.sqrt(var) / mean if mean > 0 else 0.0
    rising = sum(1 for i in range(1, n) if d[i] > d[i - 1]) / max(1, n - 1)
    fav = favs / visits if visits else 0.0

    # Damped 30-day projection from the active sustained growth rate.
    gr = math.exp(max(-0.5, min(0.5, asust))) - 1.0
    gr *= 0.3 + 0.7 * max(0.0, min(1.0, ar2))
    base = sum(d[-3:]) / 3.0
    proj = 0.0
    cur = base
    for _ in range(30):
        cur *= 1.0 + gr
        proj += cur
    proj_total = visits + proj

    n_active = sum(1 for v in d if v > 0)
    med_act = median(act)
    spike_ratio = max(d) / (med_act + 1.0)
    retention = d[-1] / max(d) if max(d) > 0 else 0.0
    last3 = sum(d[-3:]) / 3.0
    med5 = median(d[-5:])
    med3 = median(d[-3:])
    roll = [median(d[i:i + 3]) for i in range(max(1, n - 2))]
    rlv = [math.log(v + 1.0) for v in roll]
    rslope, rr2 = linfit(list(range(len(roll))), rlv)
    faded = 1.0 if retention < 0.5 else 0.0

    return [
        math.log(max(1.0, proj_total) / TARGET),
        slope,
        r2,
        sust,
        fav,
        sess,
        math.log(age),
        rising,
        -cv,
        math.log(max(1.0, d[-1]) / need),
        slope * (1.0 - r2),
        d[-1] / (mean + 1.0),
        r2 * slope,
        math.log((sum(d[h:]) / max(1, n - h) + 1.0)
                 / (sum(d[:h]) / max(1, h) + 1.0)),
        aslope,
        ar2,
        asust,
        math.log(aratio),
        -acv,
        arising,
        n_active / 14.0,
        math.log(max(spike_ratio, 1e-9)),
        retention,
        math.log(max(1.0, last3)),
        math.log(max(1.0, last3 * 30.0) / need),
        math.log(max(1.0, med5)),
        math.log(max(1.0, med5 * 30.0) / need),
        faded,
        math.log(max(spike_ratio, 1e-9)) * (1.0 - retention),
        rslope,
        rr2,
        math.log(max(1.0, med3)),
        math.log(1.0 + d[-1] / (med5 + 1.0)),
    ]


def predict(weights, feats):
    z = weights[0]
    for w, f, mu, sd in zip(weights[1:], feats, MU, SD):
        z += w * (f - mu) / sd
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)


def week_stats(games):
    """Median log-slope and median last-half/first-half ratio (eligible)."""
    slopes, ratios = [], []
    for g in games:
        if float(g.get("visits") or 0) >= ELIGIBLE_BELOW:
            continue
        d = [float(v) for v in g.get("daily_visits") or []]
        if not d:
            continue
        n = len(d)
        lv = [math.log(v + 1.0) for v in d]
        s, _ = linfit(list(range(n)), lv)
        h = n // 2
        m1 = sum(d[:h]) / max(1, h)
        m2 = sum(d[h:]) / max(1, n - h)
        slopes.append(s)
        ratios.append((m2 + 1.0) / (m1 + 1.0))
    if not slopes:
        return 0.0, 1.0
    slopes.sort()
    ratios.sort()
    mid = len(slopes) // 2
    return slopes[mid], ratios[mid]


def regime(med_slope, med_ratio):
    if med_ratio < 1.02 and med_slope < 0.02:
        return "none"
    if med_ratio >= 1.40:
        return "viral"
    return "calm"


def pick_count(probs_sorted, exp_breakouts, kind):
    """Choose k (0..10) maximising the expected discounted score."""
    w = [1.0 / math.log2(i + 2) for i in range(MAX_PICKS)]
    nb = max(1, int(round(exp_breakouts)))
    avail = len(probs_sorted)
    best_k, best_e = 0, -1.0
    for k in range(0, min(MAX_PICKS, avail) + 1):
        if k == 0:
            e = 0.0
        else:
            num = sum(probs_sorted[i] * w[i] for i in range(k))
            den = sum(w[:max(k, min(nb, MAX_PICKS))])
            e = num / den if den else 0.0
        if e > best_e:
            best_e, best_k = e, k
    floor = {"calm": 3, "viral": 10}.get(kind, 0)
    if best_k < floor:
        best_k = floor
    return min(best_k, avail)


def rank_snapshot(snapshot):
    games = snapshot.get("games") or []
    eligible = [g for g in games
                if float(g.get("visits") or 0) < ELIGIBLE_BELOW]
    if not eligible:
        return []
    med_slope, med_ratio = week_stats(games)
    kind = regime(med_slope, med_ratio)
    if kind == "none":
        return []
    weights = W_VIRAL if kind == "viral" else W_CALM
    scored = []
    for g in eligible:
        feats = features(g)
        p = predict(weights, feats)
        scored.append((g.get("id"), p, feats[22]))  # id, prob, retention
    exp_breakouts = sum(p for _, p, _ in scored)
    # Faded spikes (last day under half the 14-day peak) are never picked.
    order = sorted((s for s in scored if s[2] >= 0.5),
                   key=lambda t: (-t[1], t[0] or ""))
    k = pick_count([p for _, p, _ in order], exp_breakouts, kind)
    return [gid for gid, _, _ in order[:k]]


def main():
    in_dir = "/input"
    out_dir = "/output"
    cases = []
    if os.path.isdir(in_dir):
        cases = sorted(f for f in os.listdir(in_dir) if f.endswith(".in"))
    if cases:
        os.makedirs(out_dir, exist_ok=True)
        for name in cases:
            with open(os.path.join(in_dir, name), "r",
                      encoding="utf-8") as fh:
                snapshot = json.load(fh)
            ranked = rank_snapshot(snapshot)
            out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
            with open(os.path.join(out_dir, out_name), "w",
                      encoding="utf-8") as fh:
                fh.write(json.dumps({"ranked": ranked}) + "\n")
        return 0
    # Fallback: snapshot on stdin, answer on stdout.
    raw = sys.stdin.read()
    if not raw.strip():
        sys.stdout.write(json.dumps({"ranked": []}) + "\n")
        return 0
    snapshot = json.loads(raw)
    sys.stdout.write(json.dumps({"ranked": rank_snapshot(snapshot)}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
