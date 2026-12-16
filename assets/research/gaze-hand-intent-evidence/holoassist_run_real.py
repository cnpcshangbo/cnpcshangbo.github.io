#!/usr/bin/env python3
"""Gaze+hand intent protocol on REAL HoloAssist data.

Episode: a fine-grained 'approach' action segment. Contact time = segment
end (hand arrives at the noun). Candidates: nouns with >=3 fine actions in
the session (median 5). Predict target noun at horizons before contact from
gaze / hand / context features, candidate-scoring logistic regression
(softmax over candidates), session-grouped split (group = R-number prefix,
a participant proxy), abstention coverage-accuracy, ECE.

Object 3D positions are NOT in HoloAssist. Proxy: leave-one-out centroid of
palm positions at that noun's other contact events (grab starts, approach
ends) in the same session. This assumes a roughly static layout within a
session and is the main caveat; a past-only centroid variant is reported as
sensitivity where available.
"""
import json, os, re, sys, collections, hashlib
import numpy as np
import fetch_hands

HERE = os.path.dirname(os.path.abspath(__file__))
HORIZONS = [-2.0, -1.5, -1.0, -0.56, -0.3, 0.0]
rng = np.random.default_rng(20261216)

def load_annotations():
    d = json.load(open(os.path.join(HERE, "data/data-annotation-trainval-v1_1.json")))
    return {x["video_name"]: x for x in d}

def session_episodes(x, mode='approach'):
    fine = [e for e in x["events"] if e["label"] == "Fine grained action"]
    fine.sort(key=lambda e: e["start"])
    cnt = collections.Counter(e["attributes"].get("Noun") for e in fine)
    cands = sorted(n for n, c in cnt.items() if c >= 3 and n not in (None, "none"))
    eps = []
    for i, e in enumerate(fine):
        verb = e["attributes"].get("Verb")
        noun = e["attributes"].get("Noun")
        prev_noun = fine[i-1]["attributes"].get("Noun") if i > 0 else None
        if mode == "approach":
            if verb != "approach":
                continue
            contact = e["end"]
        else:  # nounchange: first approach/grab/touch on a new noun
            if verb not in ("approach", "grab", "touch") or noun == prev_noun:
                continue
            contact = e["end"] if verb == "approach" else e["start"]
        if noun not in cands or e["start"] < 3.0:
            continue
        eps.append(dict(contact=contact, start=e["start"], noun=noun,
                        prev_noun=prev_noun, cands=cands))
    # contact events per noun for centroids: grab starts + approach ends
    contacts = collections.defaultdict(list)
    for e in fine:
        n = e["attributes"].get("Noun"); v = e["attributes"].get("Verb")
        if n in cands and v == "grab":
            contacts[n].append(e["start"])
        elif n in cands and v == "approach":
            contacts[n].append(e["end"])
    return eps, contacts, fine

def load_gaze(session):
    p = os.path.join(HERE, "data/eyes", session, "Export_py/Eyes/Eyes_sync.txt")
    if not os.path.exists(p):
        return None
    a = np.loadtxt(p, delimiter="\t")
    if a.ndim == 1:
        a = a[None, :]
    t, origin, direc, valid = a[:, 0], a[:, 2:5], a[:, 5:8], a[:, 8] > 0
    n = np.linalg.norm(direc, axis=1, keepdims=True)
    direc = direc / np.maximum(n, 1e-9)
    return t[valid], origin[valid], direc[valid]

def palm_at(t_arr, p_arr, t):
    if len(t_arr) == 0:
        return None
    i = np.argmin(np.abs(t_arr - t))
    if abs(t_arr[i] - t) > 0.2:
        return None
    return p_arr[i]

def build_dataset(max_sessions=140, min_eps=2, mode='approach'):
    ann = load_annotations()
    idx = json.load(open(os.path.join(HERE, "data/hands_index.json")))
    index = {e["name"]: e for e in idx["entries"]}
    sessions = []
    seen = set()
    for e in idx["entries"]:
        s = e["name"].split("/")[0]
        if s not in seen:
            seen.add(s); sessions.append(s)
    selected = []
    for s in sessions:
        x = ann.get(s)
        if x is None:
            continue
        eps, contacts, fine = session_episodes(x, mode)
        if len(eps) >= min_eps:
            selected.append((s, x, eps, contacts, fine))
        if len(selected) >= max_sessions:
            break
    print(f"selected {len(selected)} sessions, {sum(len(e) for _,_,e,_,_ in selected)} approach episodes", flush=True)

    # prefetch hand slices in parallel (latency-bound range requests)
    import concurrent.futures
    def _prefetch(item):
        s, x, eps, contacts, fine = item
        duration = x["videoMetadata"]["duration"]["seconds"]
        intervals = [(e["contact"] - 2.7, e["contact"] + 0.1) for e in eps]
        for n, ts in contacts.items():
            intervals += [(t, t) for t in ts]
        return fetch_hands.fetch_session(s, duration, intervals, index, tag=mode)
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        paths = list(ex.map(_prefetch, selected))
    print(f"prefetched hands, {fetch_hands.FETCHED[0]/1e6:.0f} MB fetched this run", flush=True)

    records = []
    for si, (s, x, eps, contacts, fine) in enumerate(selected):
        path = paths[si]
        hz = np.load(path)
        gaze = load_gaze(s)
        if gaze is None:
            print(s, "no gaze, skip"); continue
        gt, go, gd = gaze
        hands = [(hz["left_t"], hz["left_p"]), (hz["right_t"], hz["right_p"])]
        # contact points per noun: EACH hand's palm at contact times, kept as
        # a point set (averaging both hands corrupts it; objects also move).
        cent_pts = {}
        for n, ts in contacts.items():
            pts = []
            for t in ts:
                for ht, hp in hands:
                    p = palm_at(ht, hp, t)
                    if p is not None:
                        pts.append((t, p))
            cent_pts[n] = pts
        for e in eps:
            # LOO contact-point sets per candidate (exclude own contact window)
            cent, cent_past = {}, {}
            for n in e["cands"]:
                pts = [(t, p) for t, p in cent_pts.get(n, [])
                       if abs(t - e["contact"]) > 0.5]
                if pts:
                    cent[n] = [p for _, p in pts]
                past = [p for t, p in pts if t < e["contact"] - 2.7]
                if past:
                    cent_past[n] = past
            if e["noun"] not in cent or len(cent) < 3:
                continue
            cands = [n for n in e["cands"] if n in cent]
            records.append(dict(session=s, task=x["taskType"], contact=e["contact"],
                                noun=e["noun"], prev_noun=e["prev_noun"], cands=cands,
                                cent={n: [p.tolist() for p in cent[n]] for n in cands},
                                cent_past={n: [p.tolist() for p in cent_past[n]]
                                           for n in cands if n in cent_past},
                                gt=gt, go=go, gd=gd, hands=hands, fine=fine))
        if (si + 1) % 20 == 0:
            print(f"{si+1}/{len(selected)} sessions, {len(records)} usable episodes, "
                  f"fetched {fetch_hands.FETCHED[0]/1e6:.0f} MB", flush=True)
    return records

def features(rec, horizon, trans_logp):
    """Per-candidate feature dict at contact+horizon."""
    tc = rec["contact"] + horizon
    gt, go, gd = rec["gt"], rec["go"], rec["gd"]
    m = (gt >= rec["contact"] - 2.6) & (gt <= tc)
    m_recent = (gt >= tc - 0.5) & (gt <= tc)
    # past action counts (context)
    past = [e for e in rec["fine"] if e["end"] <= rec["contact"] - 2.6]
    past_cnt = collections.Counter(e["attributes"].get("Noun") for e in past)
    total_past = max(sum(past_cnt.values()), 1)
    out = []
    cents = [np.array(rec["cent"][n]) for n in rec["cands"]]  # each (P,3) point set
    def gaze_cos(mask):
        # per candidate: max cos angle over its contact points, per sample
        cols = []
        for pts in cents:
            to_obj = pts[None, :, :] - go[mask][:, None, :]      # T,P,3
            to_obj /= np.maximum(np.linalg.norm(to_obj, axis=2, keepdims=True), 1e-9)
            cols.append(np.einsum("tpj,tj->tp", to_obj, gd[mask]).max(axis=1))
        return np.stack(cols, axis=1)                            # T,K
    if m.sum() > 0:
        cosang = gaze_cos(m)
        ang = np.degrees(np.arccos(np.clip(cosang, -1, 1)))
        nearest = np.argmin(ang, axis=1)
        dwell = np.array([np.mean((nearest == k) & (ang[:, k] < 20))
                          for k in range(len(cents))])
        mean_cos = cosang.mean(axis=0)
        cos_r = gaze_cos(m_recent).mean(axis=0) if m_recent.sum() > 0 else mean_cos
    else:
        dwell = np.zeros(len(cents)); mean_cos = np.zeros(len(cents)); cos_r = mean_cos
    for k, n in enumerate(rec["cands"]):
        pts = cents[k]
        # hand features: closest hand to closest contact point
        best = None
        for ht, hp in rec["hands"]:
            p_now = palm_at(ht, hp, tc)
            p_prev = palm_at(ht, hp, tc - 0.5)
            if p_now is None:
                continue
            dvec = pts - p_now
            dists = np.linalg.norm(dvec, axis=1)
            j = int(np.argmin(dists)); dist = float(dists[j]); c = pts[j]
            closing = 0.0; heading = 0.0
            if p_prev is not None:
                vel = (p_now - p_prev) / 0.5
                to_c = c - p_now; d = np.linalg.norm(to_c) + 1e-9
                closing = float(np.dot(vel, to_c / d))
                sp = np.linalg.norm(vel)
                heading = float(np.dot(vel / sp, to_c / d)) if sp > 0.05 else 0.0
            cand = (dist, closing, heading)
            if best is None or dist < best[0]:
                best = cand
        if best is None:
            best = (2.0, 0.0, 0.0)
        out.append(dict(
            gaze_dwell=float(dwell[k]), gaze_cos=float(mean_cos[k]),
            gaze_cos_recent=float(cos_r[k]),
            hand_dist=float(best[0]), hand_closing=float(best[1]),
            hand_heading=float(best[2]),
            ctx_trans=float(trans_logp.get((rec["prev_noun"], n), -4.0)),
            ctx_freq=float(past_cnt.get(n, 0) / total_past),
            ctx_is_prev=float(n == rec["prev_noun"]),
        ))
    return out

FEAT_GROUPS = {
    "context": ["ctx_trans", "ctx_freq", "ctx_is_prev"],
    "gaze": ["gaze_dwell", "gaze_cos", "gaze_cos_recent"],
    "hand": ["hand_dist", "hand_closing", "hand_heading"],
    "gaze+hand": ["gaze_dwell", "gaze_cos", "gaze_cos_recent",
                  "hand_dist", "hand_closing", "hand_heading"],
    "gaze+hand+context": ["gaze_dwell", "gaze_cos", "gaze_cos_recent",
                          "hand_dist", "hand_closing", "hand_heading",
                          "ctx_trans", "ctx_freq", "ctx_is_prev"],
}

def fit_softmax(X_list, y_list, l2=0.3, iters=600, lr=0.5):
    """X_list: per-episode (K,F) arrays. Candidate-scoring logistic."""
    F = X_list[0].shape[1]
    mu = np.concatenate(X_list).mean(0); sd = np.concatenate(X_list).std(0) + 1e-9
    Xs = [(X - mu) / sd for X in X_list]
    w = np.zeros(F)
    for it in range(iters):
        grad = l2 * w / len(Xs)
        for X, y in zip(Xs, y_list):
            s = X @ w; s -= s.max()
            p = np.exp(s); p /= p.sum()
            g = p.copy(); g[y] -= 1
            grad += X.T @ g / len(Xs)
        w -= lr * grad
    return w, mu, sd

def predict(X_list, w, mu, sd):
    probs = []
    for X in X_list:
        s = ((X - mu) / sd) @ w; s -= s.max()
        p = np.exp(s); probs.append(p / p.sum())
    return probs

def ece(probs, y):
    conf = np.array([p.max() for p in probs])
    correct = np.array([p.argmax() == yy for p, yy in zip(probs, y)], dtype=float)
    bins = np.linspace(0, 1, 11); out = 0.0
    for i in range(10):
        m = (conf > bins[i]) & (conf <= bins[i+1])
        if m.sum():
            out += m.mean() * abs(conf[m].mean() - correct[m].mean())
    return float(out)

def run_mode(mode):
    records = build_dataset(mode=mode)
    # group split by R-number prefix (participant proxy), deterministic hash
    def group(s):
        m = re.match(r"([A-Za-z]+\d+)", s)
        return m.group(1) if m else s
    groups = sorted({group(r["session"]) for r in records})
    test_groups = {g for g in groups
                   if int(hashlib.md5(g.encode()).hexdigest(), 16) % 10 < 3}
    train = [r for r in records if group(r["session"]) not in test_groups]
    test = [r for r in records if group(r["session"]) in test_groups]
    print(f"episodes {len(records)} train {len(train)} test {len(test)}; "
          f"sessions {len({r['session'] for r in records})} groups {len(groups)}", flush=True)
    # transition log-probs from train fine actions
    trans = collections.Counter(); prev_tot = collections.Counter()
    seen_sess = set()
    for r in train:
        if r["session"] in seen_sess:
            continue
        seen_sess.add(r["session"])
        nouns = [e["attributes"].get("Noun") for e in r["fine"]]
        for a, b in zip(nouns, nouns[1:]):
            trans[(a, b)] += 1; prev_tot[a] += 1
    vocab = {b for _, b in trans}
    trans_logp = {(a, b): np.log((c + 0.5) / (prev_tot[a] + 0.5 * max(len(vocab), 1)))
                  for (a, b), c in trans.items()}

    results = {"n_episodes": len(records), "n_train": len(train), "n_test": len(test),
               "n_sessions": len({r["session"] for r in records}),
               "n_groups": len(groups),
               "tasks": dict(collections.Counter(r["task"] for r in records)),
               "cand_median": float(np.median([len(r["cands"]) for r in records])),
               "chance_mean": float(np.mean([1/len(r["cands"]) for r in test])),
               "horizons": {}}
    for h in HORIZONS:
        ftr = [features(r, h, trans_logp) for r in train]
        fte = [features(r, h, trans_logp) for r in test]
        ytr = [r["cands"].index(r["noun"]) for r in train]
        yte = [r["cands"].index(r["noun"]) for r in test]
        hr = {}
        # heuristic baselines on test
        hr["heur_gaze_dwell"] = {"acc": float(np.mean(
            [np.argmax([f["gaze_dwell"] for f in ep]) == y for ep, y in zip(fte, yte)]))}
        hr["heur_hand_dist"] = {"acc": float(np.mean(
            [np.argmin([f["hand_dist"] for f in ep]) == y for ep, y in zip(fte, yte)]))}
        for name, cols in FEAT_GROUPS.items():
            Xtr = [np.array([[f[c] for c in cols] for f in ep]) for ep in ftr]
            Xte = [np.array([[f[c] for c in cols] for f in ep]) for ep in fte]
            w, mu, sd = fit_softmax(Xtr, ytr)
            probs = predict(Xte, w, mu, sd)
            corr = np.array([p.argmax() == y for p, y in zip(probs, yte)], dtype=float)
            acc = float(corr.mean())
            boot = [corr[rng.integers(0, len(corr), len(corr))].mean() for _ in range(500)]
            entry = {"acc": acc, "ece": ece(probs, yte),
                     "acc_ci95": [float(np.percentile(boot, 2.5)),
                                  float(np.percentile(boot, 97.5))]}
            if name == "gaze+hand+context":
                abst = {}
                conf = np.array([p.max() for p in probs])
                corr = np.array([p.argmax() == y for p, y in zip(probs, yte)])
                for th in [0.3, 0.5, 0.7, 0.9]:
                    m = conf >= th
                    abst[str(th)] = {"coverage": float(m.mean()),
                                     "acc_covered": float(corr[m].mean()) if m.sum() else None}
                entry["abstention"] = abst
            hr[name] = entry
        results["horizons"][str(h)] = hr
        print(h, {k: round(v["acc"], 3) for k, v in hr.items()}, flush=True)
    print(mode, "done; fetched MB", fetch_hands.FETCHED[0] / 1e6, flush=True)
    return results

def main():
    out = {mode: run_mode(mode) for mode in ("approach", "nounchange")}
    json.dump(out, open(os.path.join(HERE, "results.json"), "w"), indent=1)
    print("wrote results.json")

if __name__ == "__main__":
    main()
