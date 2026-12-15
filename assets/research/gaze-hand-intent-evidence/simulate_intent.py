#!/usr/bin/env python3
"""Simulation study: gaze + hand + context evidence accumulation for
short-term object-intent prediction, with abstention.

This is a SIMULATION, not real egocentric data. Parameters are anchored to
published eye-hand timing where possible:
  - first object-related fixation leads manipulation by ~0.56 s, gaze moves
    to the next object ~0.61 s before the previous act ends, ~7 fixations
    per ~3.3 s object-related act (Land, Mennie & Rusted 1999,
    doi:10.1068/p2935).
Everything else (object layout, fixation target probabilities, hand noise)
is a stated modelling choice, listed in PARAMS and in the note.

Task: K candidate objects on a table. One is the target of the next
manipulation (contact at t=0). At horizons t<0 we predict the target from
  gaze:   dwell share per object from fixations up to t
  hand:   heading alignment + closing rate of the hand toward each object
  context: task-script prior over objects (previous act -> next object)
Models are candidate-scoring logistic regressions (shared weights), fitted
on a train split, evaluated on a held-out split. Abstention = predict only
when max posterior >= threshold; report coverage vs accuracy.

Run:  python3 simulate_intent.py   (writes results.json, prints tables)
"""
import json
import numpy as np

SEED = 20261215
PARAMS = dict(
    n_episodes=6000,
    K=6,                      # candidate objects
    table_radius=0.45,        # m, objects on a ring-ish scatter
    gaze_start=-2.6,          # s, fixations begin (locating phase)
    gaze_lead_mean=0.56,      # s, Land et al. 1999 first-fixation lead
    gaze_lead_sd=0.25,
    fixation_rate=7 / 3.3,    # fixations/s, Land et al. 1999
    p_fix_target_early=0.30,  # fixation on target before gaze lead window
    p_fix_target_late=0.72,   # fixation on target inside lead window
    p_fix_distractor_bias=0.5,  # distractors sampled by salience^this
    hand_start_mean=-0.85,    # s, hand starts moving toward target
    hand_start_sd=0.30,
    hand_speed=0.55,          # m/s nominal approach speed
    hand_heading_sd=0.55,     # rad, heading noise at movement onset, decays
    context_strength=0.55,    # P(next object = scripted successor)
    horizons=[-2.0, -1.5, -1.0, -0.56, -0.3, 0.0],
)


def simulate(rng, P):
    n, K = P["n_episodes"], P["K"]
    # object positions: jittered ring
    ang = np.linspace(0, 2 * np.pi, K, endpoint=False)[None, :] \
        + rng.normal(0, 0.25, (n, K))
    rad = P["table_radius"] * rng.uniform(0.7, 1.15, (n, K))
    objs = np.stack([rad * np.cos(ang), rad * np.sin(ang)], -1)  # n,K,2
    salience = rng.uniform(0.4, 1.6, (n, K))
    # context: previous object -> scripted successor (a fixed permutation
    # per episode is too strong; successor is target w.p. context_strength)
    prev = rng.integers(0, K, n)
    successor = (prev + rng.integers(1, K, n)) % K
    follow = rng.random(n) < P["context_strength"]
    target = np.where(follow, successor, rng.integers(0, K, n))
    # context prior feature: 1 for successor, 0 else (model learns weight)
    ctx = np.zeros((n, K)); ctx[np.arange(n), successor] = 1.0

    lead = np.clip(rng.normal(P["gaze_lead_mean"], P["gaze_lead_sd"], n),
                   0.05, 1.6)                      # gaze-on-target onset = -lead
    hand_start = np.clip(rng.normal(P["hand_start_mean"],
                                    P["hand_start_sd"], n), -2.2, -0.05)
    # hand rest position near body centre, slightly random
    hand0 = rng.normal(0, 0.06, (n, 2)) + np.array([0.0, -0.15])

    feats = {}
    for t in P["horizons"]:
        # --- gaze dwell up to t ---
        dur = max(t - P["gaze_start"], 0.0)
        nfix = rng.poisson(P["fixation_rate"] * dur, n)
        dwell = np.zeros((n, K))
        for i in range(n):
            if nfix[i] == 0:
                continue
            ft = np.sort(rng.uniform(P["gaze_start"], t, nfix[i])) \
                if t > P["gaze_start"] else np.array([])
            late = ft >= -lead[i]
            p_t = np.where(late, P["p_fix_target_late"],
                           P["p_fix_target_early"])
            on_target = rng.random(nfix[i]) < p_t
            w = salience[i] ** P["p_fix_distractor_bias"]
            w = w / w.sum()
            picks = rng.choice(K, size=nfix[i], p=w)
            picks = np.where(on_target, target[i], picks)
            # dwell time per fixation ~ Exp, mean 1/rate
            dw = rng.exponential(1.0 / P["fixation_rate"], nfix[i])
            np.add.at(dwell[i], picks, dw)
        gaze_feat = dwell / (dwell.sum(1, keepdims=True) + 1e-9)
        gaze_feat = np.where(dwell.sum(1, keepdims=True) > 0, gaze_feat,
                             1.0 / K)
        # --- hand heading / closing up to t ---
        prog = np.clip((t - hand_start) /
                       np.maximum(-hand_start, 1e-6), 0, 1)  # 0..1 to contact
        tgt_pos = objs[np.arange(n), target]
        # hand position: moves toward target, lateral noise decays with prog
        lat_sd = 0.10 * (1 - prog) + 0.012
        perp = np.stack([-(tgt_pos - hand0)[:, 1],
                         (tgt_pos - hand0)[:, 0]], -1)
        perp /= (np.linalg.norm(perp, axis=1, keepdims=True) + 1e-9)
        hand_pos = hand0 + prog[:, None] * (tgt_pos - hand0) \
            + rng.normal(0, 1, (n, 1)) * lat_sd[:, None] * perp
        # heading: direction of travel with noise, only if hand has started
        true_dir = tgt_pos - hand0
        true_dir /= (np.linalg.norm(true_dir, axis=1, keepdims=True) + 1e-9)
        head_sd = P["hand_heading_sd"] * (1 - prog) + 0.06
        rot = rng.normal(0, 1, n) * head_sd
        cosr, sinr = np.cos(rot), np.sin(rot)
        heading = np.stack([cosr * true_dir[:, 0] - sinr * true_dir[:, 1],
                            sinr * true_dir[:, 0] + cosr * true_dir[:, 1]], -1)
        to_obj = objs - hand_pos[:, None, :]
        dist = np.linalg.norm(to_obj, axis=-1) + 1e-9
        align = np.einsum('nkd,nd->nk', to_obj / dist[:, :, None], heading)
        started = (t >= hand_start).astype(float)
        hand_feat = started[:, None] * align
        dist_feat = -dist  # closer object more likely, weak cue
        feats[t] = dict(gaze=gaze_feat, hand=hand_feat, dist=dist_feat,
                        ctx=ctx, started=started)
    return target, feats


def fit_predict(Xtr, ytr, Xte, l2=1.0, iters=400, lr=0.5):
    """Candidate-scoring logistic regression: score_k = w . x_k (+ bias)."""
    n, K, d = Xtr.shape
    w = np.zeros(d + 1)
    Xtr1 = np.concatenate([Xtr, np.ones((n, K, 1))], -1)
    Xte1 = np.concatenate([Xte, np.ones((Xte.shape[0], K, 1))], -1)
    Y = np.zeros((n, K)); Y[np.arange(n), ytr] = 1.0
    for _ in range(iters):
        s = Xtr1 @ w
        s -= s.max(1, keepdims=True)
        p = np.exp(s); p /= p.sum(1, keepdims=True)
        g = np.einsum('nk,nkd->d', p - Y, Xtr1) / n + l2 * w / n
        g[-1] -= l2 * w[-1] / n
        w -= lr * g
    s = Xte1 @ w
    s -= s.max(1, keepdims=True)
    p = np.exp(s); p /= p.sum(1, keepdims=True)
    return p, w


def ece(p, y, bins=10):
    conf, pred = p.max(1), p.argmax(1)
    correct = (pred == y).astype(float)
    out = 0.0
    for b in range(bins):
        m = (conf > b / bins) & (conf <= (b + 1) / bins)
        if m.sum():
            out += m.mean() * abs(correct[m].mean() - conf[m].mean())
    return float(out)


def main():
    rng = np.random.default_rng(SEED)
    P = PARAMS
    y, feats = simulate(rng, P)
    n = P["n_episodes"]
    idx = rng.permutation(n)
    tr, te = idx[: n // 2], idx[n // 2:]
    models = {
        "context": ["ctx"],
        "gaze": ["gaze"],
        "hand": ["hand", "dist"],
        "gaze+hand": ["gaze", "hand", "dist"],
        "gaze+hand+context": ["gaze", "hand", "dist", "ctx"],
    }
    results = {"seed": SEED, "params": {k: v for k, v in P.items()},
               "n_train": int(len(tr)), "n_test": int(len(te)),
               "chance": 1.0 / P["K"], "horizons": {}}
    print(f"n={n} train={len(tr)} test={len(te)} K={P['K']} "
          f"chance={1/P['K']:.3f}")
    for t in P["horizons"]:
        f = feats[t]
        row = {}
        print(f"\nhorizon t={t:+.2f}s  hand-started(test)="
              f"{f['started'][te].mean():.3f}")
        for name, keys in models.items():
            X = np.stack([f[k] for k in keys], -1)
            p, w = fit_predict(X[tr], y[tr], X[te])
            acc = float((p.argmax(1) == y[te]).mean())
            row[name] = {"acc": acc, "ece": ece(p, y[te]),
                         "weights": [float(x) for x in w]}
            print(f"  {name:20s} acc={acc:.4f} ece={row[name]['ece']:.4f}")
            if name == "gaze+hand+context":
                # abstention: coverage / accuracy by threshold
                conf, pred = p.max(1), p.argmax(1)
                correct = pred == y[te]
                abst = {}
                for thr in [0.0, 0.3, 0.5, 0.7, 0.9]:
                    m = conf >= thr
                    abst[str(thr)] = {
                        "coverage": float(m.mean()),
                        "acc_covered": float(correct[m].mean())
                        if m.sum() else None}
                    print(f"    abstain thr={thr:.1f} coverage="
                          f"{m.mean():.3f} acc@covered="
                          f"{correct[m].mean() if m.sum() else float('nan'):.4f}")
                row[name]["abstention"] = abst
        results["horizons"][str(t)] = row
    # sensitivity: one parameter changed at a time, same seed/split sizes
    import copy
    sens = {}
    for label, over in [("weak-context", dict(context_strength=0.25)),
                        ("strong-gaze", dict(p_fix_target_late=0.85,
                                             p_fix_target_early=0.45)),
                        ("noisy-hand", dict(hand_heading_sd=0.9))]:
        P2 = copy.deepcopy(P); P2.update(over)
        rng2 = np.random.default_rng(SEED)
        y2, f2 = simulate(rng2, P2)
        idx2 = rng2.permutation(len(y2))
        tr2, te2 = idx2[:3000], idx2[3000:]
        sens[label] = {}
        print(f"\nsensitivity {label} {over}")
        for t in [-1.0, -0.56]:
            row = {}
            for name, keys in [("gaze", ["gaze"]),
                               ("hand", ["hand", "dist"]),
                               ("fused+ctx",
                                ["gaze", "hand", "dist", "ctx"])]:
                X = np.stack([f2[t][k] for k in keys], -1)
                p, _ = fit_predict(X[tr2], y2[tr2], X[te2])
                row[name] = float((p.argmax(1) == y2[te2]).mean())
            sens[label][str(t)] = row
            print(f"  t={t:+.2f}s " +
                  " ".join(f"{k}={v:.4f}" for k, v in row.items()))
    results["sensitivity"] = sens
    with open("results.json", "w") as fh:
        json.dump(results, fh, indent=2)
    print("\nwrote results.json")


if __name__ == "__main__":
    main()
