"""Ego-Exo4D keystep full protocol at scale with ego_pose_pseudo_gt hand.
Same episode/feature/model family as run_egoexo.py Tier B, plus hand leg from
automatic (pseudo-GT) aria01 wrist points (cache from pseudo_extract.py).
Episodes: keystep transitions in takes with pseudo hand coverage.
Context/gaze profiles from full keystep train (as Tier B); hand profiles
from pseudo-covered train episodes."""
import json, os, collections, math, csv
import numpy as np

R = os.path.expanduser('~/egoexo-data')
HORIZONS = [-2.0, -1.5, -1.0, -0.56, -0.3, 0.0]
rng = np.random.default_rng(20261217)
takes = {t['take_uid']: t for t in json.load(open(R + '/takes.json'))}
wrist = dict(np.load(os.path.expanduser('~/pseudo_wrist_cache.npz')))

def load_keystep(split):
    return json.load(open(f'{R}/annotations/keystep_{split}.json'))['annotations']

gaze_cache = {}
def gaze_array(take_name):
    if take_name in gaze_cache: return gaze_cache[take_name]
    p = f'{R}/takes/{take_name}/eye_gaze/general_eye_gaze_2d.csv'
    if not os.path.exists(p):
        gaze_cache[take_name] = None; return None
    ts, xs, ys = [], [], []
    with open(p) as f:
        for row in csv.DictReader(f):
            if not row['x'] or not row['y']: continue
            ts.append(int(row['frame_num']) / 10.0)
            xs.append(float(row['x']) / 1408.0); ys.append(float(row['y']) / 1408.0)
    t = np.array(ts); x = np.array(xs); y = np.array(ys)
    ok = (x >= 0) & (x <= 1) & (y >= 0) & (y <= 1)
    t, x, y = t[ok], x[ok], y[ok]
    spd = np.zeros_like(x)
    if len(x) > 1:
        spd[1:] = np.hypot(np.diff(x), np.diff(y)) / np.maximum(np.diff(t), 1e-3)
    gaze_cache[take_name] = (t, x, y, spd)
    return gaze_cache[take_name]

def gaze_summary(take_name, t_end):
    arr = gaze_array(take_name)
    if arr is None: return None
    t, x, y, spd = arr
    i0 = np.searchsorted(t, t_end - 2.6); i1 = np.searchsorted(t, t_end, 'right')
    if i1 - i0 < 3: return None
    return np.array([x[i0:i1].mean(), y[i0:i1].mean(),
                     math.hypot(x[i0:i1].std(), y[i0:i1].std()), np.median(spd[i0:i1])])

def hand_summary(uid, t_end):
    pts = wrist.get(uid)
    if pts is None or len(pts) == 0: return None
    m = (pts[:, 0] >= t_end - 2.6) & (pts[:, 0] <= t_end)
    w = pts[m]
    if len(w) < 3: return None
    cents = {}
    for t, x, y in w: cents.setdefault(round(float(t), 3), []).append((x, y))
    ct = sorted(cents)
    cx = np.array([np.mean([p[0] for p in cents[t]]) for t in ct])
    cy = np.array([np.mean([p[1] for p in cents[t]]) for t in ct])
    spd = np.median(np.hypot(np.diff(cx), np.diff(cy)) / np.maximum(np.diff(ct), 1e-3)) if len(ct) > 2 else 0.0
    # in-frame frac proxy: points / (2 wrists * 78 frames @30fps in 2.6s)
    return np.array([w[:, 1].mean(), w[:, 2].mean(), spd, len(w) / 156.0])

def build_episodes(split, require_pseudo):
    ann = load_keystep(split); eps = []
    for uid, v in ann.items():
        if uid not in takes: continue
        if require_pseudo and uid not in wrist: continue
        segs = sorted(v['segments'], key=lambda s: s['start_time'])
        steps = sorted(set(s['step_unique_id'] for s in segs))
        if len(steps) < 3: continue
        seen = collections.Counter(); last_t = {}
        for i, (a, b) in enumerate(zip(segs, segs[1:])):
            seen[a['step_unique_id']] += 1; last_t[a['step_unique_id']] = a['start_time']
            if a['step_unique_id'] == b['step_unique_id']: continue
            t = b['start_time']
            if t < 2.6: continue
            eps.append(dict(uid=uid, take_name=v['take_name'], scenario=v['scenario'],
                            participant=takes[uid]['participant_uid'], t=t,
                            prev=a['step_unique_id'], target=b['step_unique_id'],
                            candidates=[s for s in steps if s != a['step_unique_id']],
                            seen=dict(seen), last_t=dict(last_t),
                            norm_pos=i / max(len(segs) - 1, 1)))
    return eps

train_all = build_episodes('train', False)
train_p = build_episodes('train', True)
val_p = build_episodes('val', True)
print('episodes train_all', len(train_all), 'train_pseudo', len(train_p), 'val_pseudo', len(val_p), flush=True)

trans = collections.defaultdict(collections.Counter)
scen_freq = collections.defaultdict(collections.Counter)
pos_sum = collections.defaultdict(list)
for ep in train_all:
    trans[ep['prev']][ep['target']] += 1
    scen_freq[ep['scenario']][ep['target']] += 1
    pos_sum[ep['target']].append(ep['norm_pos'])
cand_pos = {k: float(np.mean(v)) for k, v in pos_sum.items()}

def profiles(eps, fn):
    acc = collections.defaultdict(list)
    for ep in eps:
        for h in HORIZONS:
            s = fn(ep, ep['t'] + h)
            if s is not None: acc[(h, ep['target'])].append(s)
    return {k: np.mean(v, axis=0) for k, v in acc.items() if len(v) >= 3}

gaze_prof = profiles(train_all, lambda ep, te: gaze_summary(ep['take_name'], te))
hand_prof = profiles(train_p, lambda ep, te: hand_summary(ep['uid'], te))
print('profiles gaze', len(gaze_prof), 'hand', len(hand_prof), flush=True)

CTX = ['log_trans', 'log_scen_freq', 'seen_sofar', 'count_sofar', 'recency', 'pos_diff']
GAZE = ['gaze_dist', 'gaze_std_diff', 'gaze_spd_diff', 'gaze_prof_missing', 'gaze_cur_missing']
HAND = ['hand_dist', 'hand_spd_diff', 'hand_frac_diff', 'hand_prof_missing', 'hand_cur_missing']

def ep_features(ep, h):
    gcur = gaze_summary(ep['take_name'], ep['t'] + h)
    hcur = hand_summary(ep['uid'], ep['t'] + h)
    rows = []
    prev_tot = sum(trans[ep['prev']].values()); scen_tot = sum(scen_freq[ep['scenario']].values())
    for c in ep['candidates']:
        f = {}
        f['log_trans'] = math.log((trans[ep['prev']][c] + 0.1) / (prev_tot + 0.1 * 50))
        f['log_scen_freq'] = math.log((scen_freq[ep['scenario']][c] + 0.1) / (scen_tot + 0.1 * 50))
        f['seen_sofar'] = 1.0 if ep['seen'].get(c, 0) > 0 else 0.0
        f['count_sofar'] = math.log1p(ep['seen'].get(c, 0))
        f['recency'] = 1.0 / (1.0 + (ep['t'] - ep['last_t'][c])) if c in ep['last_t'] else 0.0
        f['pos_diff'] = -abs(cand_pos.get(c, 0.5) - ep['norm_pos'])
        gp = gaze_prof.get((h, c))
        f['gaze_prof_missing'] = 1.0 if gp is None else 0.0
        f['gaze_cur_missing'] = 1.0 if gcur is None else 0.0
        if gp is not None and gcur is not None:
            f['gaze_dist'] = -float(np.hypot(gcur[0] - gp[0], gcur[1] - gp[1]))
            f['gaze_std_diff'] = -abs(float(gcur[2] - gp[2])); f['gaze_spd_diff'] = -abs(float(gcur[3] - gp[3]))
        else: f['gaze_dist'] = f['gaze_std_diff'] = f['gaze_spd_diff'] = 0.0
        hp_ = hand_prof.get((h, c))
        f['hand_prof_missing'] = 1.0 if hp_ is None else 0.0
        f['hand_cur_missing'] = 1.0 if hcur is None else 0.0
        if hp_ is not None and hcur is not None:
            f['hand_dist'] = -float(np.hypot(hcur[0] - hp_[0], hcur[1] - hp_[1]))
            f['hand_spd_diff'] = -abs(float(hcur[2] - hp_[2])); f['hand_frac_diff'] = -abs(float(hcur[3] - hp_[3]))
        else: f['hand_dist'] = f['hand_spd_diff'] = f['hand_frac_diff'] = 0.0
        rows.append(f)
    return rows

def design(eps, h, feat_names):
    X, y, grp = [], [], []
    for i, ep in enumerate(eps):
        rows = ep_features(ep, h)
        for j, c in enumerate(ep['candidates']):
            X.append([rows[j][k] for k in feat_names])
            y.append(1.0 if c == ep['target'] else 0.0); grp.append(i)
    return np.array(X), np.array(y), np.array(grp)

def fit_predict(Xtr, ytr, gtr, Xte, gte, l2=0.01, epochs=400):
    mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-9
    Xtr = (Xtr - mu) / sd; Xte = (Xte - mu) / sd
    w = np.zeros(Xtr.shape[1]); m = np.zeros_like(w); v = np.zeros_like(w)
    n_grp = gtr.max() + 1
    for ep_i in range(epochs):
        s = Xtr @ w
        smax = np.full(n_grp, -1e18); np.maximum.at(smax, gtr, s)
        e = np.exp(s - smax[gtr]); denom = np.bincount(gtr, weights=e, minlength=n_grp)
        p = e / denom[gtr]
        grad = Xtr.T @ (p - ytr) / n_grp + l2 * w
        m = 0.9 * m + 0.1 * grad; v = 0.999 * v + 0.001 * grad ** 2
        w -= 0.05 * (m / (1 - 0.9 ** (ep_i + 1))) / (np.sqrt(v / (1 - 0.999 ** (ep_i + 1))) + 1e-8)
    s = Xte @ w; n_te = gte.max() + 1
    smax = np.full(n_te, -1e18); np.maximum.at(smax, gte, s)
    e = np.exp(s - smax[gte]); denom = np.bincount(gte, weights=e, minlength=n_te)
    return e / denom[gte]

def evaluate(eps_te, probs):
    correct, conf, idx = [], [], 0
    for ep in eps_te:
        k = len(ep['candidates']); p = probs[idx:idx + k]; idx += k
        correct.append(1.0 if ep['candidates'][int(np.argmax(p))] == ep['target'] else 0.0)
        conf.append(float(p.max()))
    correct = np.array(correct); conf = np.array(conf); ece = 0.0
    for b in range(10):
        m = (conf >= b / 10) & (conf < (b + 1) / 10 if b < 9 else conf <= 1.0)
        if m.sum(): ece += m.mean() * abs(correct[m].mean() - conf[m].mean())
    abst = {}
    for th in [0.2, 0.3, 0.4, 0.5, 0.7]:
        m = conf >= th
        abst[str(th)] = dict(coverage=float(m.mean()),
                             accuracy=float(correct[m].mean()) if m.sum() else None, n=int(m.sum()))
    return dict(accuracy=float(correct.mean()), ece=float(ece), abstention=abst, correct=correct)

ablations = {'context': CTX, 'gaze': GAZE, 'hand': HAND, 'gaze+hand': GAZE + HAND, 'fused': CTX + GAZE + HAND}
all_feats = CTX + GAZE + HAND
out = {}
for h in HORIZONS:
    Xtr, ytr, gtr = design(train_p, h, all_feats)
    Xte, yte, gte = design(val_p, h, all_feats)
    out[str(h)] = {}; corrects = {}
    for ab, feats in ablations.items():
        cols = [all_feats.index(f) for f in feats]
        p = fit_predict(Xtr[:, cols], ytr, gtr, Xte[:, cols], gte)
        ev = evaluate(val_p, p); corrects[ab] = ev.pop('correct')
        out[str(h)][ab] = ev
        print(h, ab, round(ev['accuracy'], 4), 'ece', round(ev['ece'], 4), flush=True)
    c = corrects['fused']
    boots = [c[rng.integers(0, len(c), len(c))].mean() for _ in range(1000)]
    out[str(h)]['fused']['ci95'] = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
    for pair in [('fused', 'context'), ('gaze+hand', 'gaze'), ('fused', 'gaze+hand')]:
        d = corrects[pair[0]] - corrects[pair[1]]
        boots = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(1000)]
        out[str(h)][f'diff_{pair[0]}_minus_{pair[1]}'] = dict(
            mean=float(d.mean()), ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))])

def stats(eps):
    cand = [len(e['candidates']) for e in eps]
    return dict(n=len(eps), takes=len(set(e['uid'] for e in eps)),
                participants=len(set(e['participant'] for e in eps)),
                cand_median=float(np.median(cand)),
                chance_mean=float(np.mean([1 / c for c in cand])),
                scenarios=dict(collections.Counter(e['scenario'] for e in eps).most_common()))

results = dict(definition='keystep transition, pseudo-hand-covered takes; candidates=distinct steps excl. previous',
               horizons=HORIZONS, stats=dict(train=stats(train_p), test=stats(val_p)), results=out)
json.dump(results, open(os.path.expanduser('~/pseudo_results.json'), 'w'), indent=1)
print('DONE', json.dumps(results['stats']))
