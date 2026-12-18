"""Ego-Exo4D gaze+hand intent, first run.
Episode: keystep transition (next segment start, step changes).
Candidates: distinct step_unique_ids in the take, excluding previous step.
Tier A (full protocol): transitions inside the ego_pose hand-GT window.
Tier B (scale): all keystep transitions, context/gaze only.
Official keystep train/val split (participant-disjoint, verified).
Features per candidate: context (train transition stats), gaze/hand
profile similarity (train per-step pre-transition summary profiles).
"""
import json, os, glob, collections, math, csv, sys
import numpy as np

R = os.path.expanduser('~/egoexo-data')
HORIZONS = [-2.0, -1.5, -1.0, -0.56, -0.3, 0.0]
rng = np.random.default_rng(20261217)

takes = {t['take_uid']: t for t in json.load(open(R + '/takes.json'))}

def load_keystep(split):
    return json.load(open(f'{R}/annotations/keystep_{split}.json'))['annotations']

# ---------- gaze summaries ----------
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
            ts.append(int(row['frame_num']) / 10.0)  # 10 Hz
            xs.append(float(row['x']) / 1408.0); ys.append(float(row['y']) / 1408.0)
    t = np.array(ts); x = np.array(xs); y = np.array(ys)
    ok = (x >= 0) & (x <= 1) & (y >= 0) & (y <= 1)
    t, x, y = t[ok], x[ok], y[ok]
    spd = np.zeros_like(x)
    if len(x) > 1:
        dt = np.maximum(np.diff(t), 1e-3)
        spd[1:] = np.hypot(np.diff(x), np.diff(y)) / dt
    arr = (t, x, y, spd)
    gaze_cache[take_name] = arr
    return arr

def gaze_summary(take_name, t_end):
    """window [t_end-2.6, t_end]; returns [mx,my,std,speed] or None"""
    arr = gaze_array(take_name)
    if arr is None: return None
    t, x, y, spd = arr
    i0 = np.searchsorted(t, t_end - 2.6); i1 = np.searchsorted(t, t_end, 'right')
    if i1 - i0 < 3: return None
    return np.array([x[i0:i1].mean(), y[i0:i1].mean(),
                     math.hypot(x[i0:i1].std(), y[i0:i1].std()),
                     np.median(spd[i0:i1])])

# ---------- hand summaries ----------
hand_files = {}
for split in ['train', 'val']:
    for f in glob.glob(f'{R}/annotations/ego_pose/{split}/hand/annotation/*.json'):
        hand_files[os.path.basename(f)[:-5]] = (split, f)
hand_cache = {}
def hand_points(uid):
    if uid in hand_cache: return hand_cache[uid]
    if uid not in hand_files:
        hand_cache[uid] = None; return None
    d = json.load(open(hand_files[uid][1]))
    pts = []  # (t,x,y) in-frame aria01 wrists
    frames = sorted(int(k) for k in d)
    for fr, ents in d.items():
        t = int(fr) / 30.0
        for e in ents:
            a = e.get('annotation2D', {}).get('aria01', {})
            for j in ('left_wrist', 'right_wrist'):
                if j in a:
                    x, y = a[j]['x'] / 1408.0, a[j]['y'] / 1408.0
                    if 0 <= x <= 1 and 0 <= y <= 1:
                        pts.append((t, x, y))
    pts.sort()
    out = (frames[0] / 30.0, frames[-1] / 30.0, pts) if frames else None
    hand_cache[uid] = out
    return out

def hand_summary(uid, t_end):
    hp = hand_points(uid)
    if hp is None: return None
    pts = [(t, x, y) for t, x, y in hp[2] if t_end - 2.6 <= t <= t_end]
    if len(pts) < 3: return None
    xs = np.array([p[1] for p in pts]); ys = np.array([p[2] for p in pts])
    ts = np.array([p[0] for p in pts])
    # speed from consecutive distinct-time centroids
    cents = {}
    for t, x, y in pts: cents.setdefault(round(t, 3), []).append((x, y))
    ct = sorted(cents); cx = np.array([np.mean([p[0] for p in cents[t]]) for t in ct])
    cy = np.array([np.mean([p[1] for p in cents[t]]) for t in ct])
    spd = np.median(np.hypot(np.diff(cx), np.diff(cy)) / np.maximum(np.diff(ct), 1e-3)) if len(ct) > 2 else 0.0
    return np.array([xs.mean(), ys.mean(), spd, len(pts) / 52.0])  # last ~ in-frame frac proxy (2 wrists*26 samples)

# ---------- episodes ----------
def build_episodes(split, require_hand):
    ann = load_keystep(split); eps = []
    for uid, v in ann.items():
        if uid not in takes: continue
        segs = sorted(v['segments'], key=lambda s: s['start_time'])
        steps = sorted(set(s['step_unique_id'] for s in segs))
        if len(steps) < 3: continue
        hp = hand_points(uid) if require_hand else None
        if require_hand and hp is None: continue
        seen = collections.Counter(); last_t = {}
        for i, (a, b) in enumerate(zip(segs, segs[1:])):
            seen[a['step_unique_id']] += 1; last_t[a['step_unique_id']] = a['start_time']
            if a['step_unique_id'] == b['step_unique_id']: continue
            t = b['start_time']
            if t < 2.6: continue
            if require_hand and not (hp[0] + 2.6 <= t <= hp[1]): continue
            eps.append(dict(uid=uid, take_name=v['take_name'], scenario=v['scenario'],
                            participant=takes[uid]['participant_uid'], t=t,
                            prev=a['step_unique_id'], target=b['step_unique_id'],
                            candidates=[s for s in steps if s != a['step_unique_id']],
                            seen=dict(seen), last_t=dict(last_t),
                            norm_pos=i / max(len(segs) - 1, 1)))
    return eps

# context stats + profiles from train (scale tier for gaze/context; hand tier for hand)
train_all = build_episodes('train', False)
val_all = build_episodes('val', False)
train_hand = build_episodes('train', True)
val_hand = build_episodes('val', True)
print('episodes all train/val', len(train_all), len(val_all),
      'hand train/val', len(train_hand), len(val_hand), flush=True)

trans = collections.defaultdict(collections.Counter)
scen_freq = collections.defaultdict(collections.Counter)
pos_sum = collections.defaultdict(list)
for ep in train_all:
    trans[ep['prev']][ep['target']] += 1
    scen_freq[ep['scenario']][ep['target']] += 1
    pos_sum[ep['target']].append(ep['norm_pos'])
cand_pos = {k: float(np.mean(v)) for k, v in pos_sum.items()}

def profiles(eps, summary_fn):
    """{(horizon, step): mean summary} from train episodes"""
    acc = collections.defaultdict(list)
    for ep in eps:
        for h in HORIZONS:
            s = summary_fn(ep, ep['t'] + h)
            if s is not None: acc[(h, ep['target'])].append(s)
    return {k: np.mean(v, axis=0) for k, v in acc.items() if len(v) >= 3}

gaze_prof = profiles(train_all, lambda ep, te: gaze_summary(ep['take_name'], te))
hand_prof = profiles(train_hand, lambda ep, te: hand_summary(ep['uid'], te))
print('profiles gaze', len(gaze_prof), 'hand', len(hand_prof), flush=True)

CTX = ['log_trans', 'log_scen_freq', 'seen_sofar', 'count_sofar', 'recency', 'pos_diff']
GAZE = ['gaze_dist', 'gaze_std_diff', 'gaze_spd_diff', 'gaze_prof_missing', 'gaze_cur_missing']
HAND = ['hand_dist', 'hand_spd_diff', 'hand_frac_diff', 'hand_prof_missing', 'hand_cur_missing']

def ep_features(ep, h, use_hand):
    gcur = gaze_summary(ep['take_name'], ep['t'] + h)
    hcur = hand_summary(ep['uid'], ep['t'] + h) if use_hand else None
    rows = []
    prev_tot = sum(trans[ep['prev']].values())
    scen_tot = sum(scen_freq[ep['scenario']].values())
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
            f['gaze_std_diff'] = -abs(float(gcur[2] - gp[2]))
            f['gaze_spd_diff'] = -abs(float(gcur[3] - gp[3]))
        else:
            f['gaze_dist'] = f['gaze_std_diff'] = f['gaze_spd_diff'] = 0.0
        if use_hand:
            hp_ = hand_prof.get((h, c))
            f['hand_prof_missing'] = 1.0 if hp_ is None else 0.0
            f['hand_cur_missing'] = 1.0 if hcur is None else 0.0
            if hp_ is not None and hcur is not None:
                f['hand_dist'] = -float(np.hypot(hcur[0] - hp_[0], hcur[1] - hp_[1]))
                f['hand_spd_diff'] = -abs(float(hcur[2] - hp_[2]))
                f['hand_frac_diff'] = -abs(float(hcur[3] - hp_[3]))
            else:
                f['hand_dist'] = f['hand_spd_diff'] = f['hand_frac_diff'] = 0.0
        rows.append(f)
    return rows

def design(eps, h, feat_names, use_hand):
    X, y, grp = [], [], []
    for i, ep in enumerate(eps):
        rows = ep_features(ep, h, use_hand)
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
        # group softmax
        smax = np.full(n_grp, -1e18); np.maximum.at(smax, gtr, s)
        e = np.exp(s - smax[gtr]); denom = np.bincount(gtr, weights=e, minlength=n_grp)
        p = e / denom[gtr]
        grad = Xtr.T @ (p - ytr) / n_grp + l2 * w
        m = 0.9 * m + 0.1 * grad; v = 0.999 * v + 0.001 * grad ** 2
        w -= 0.05 * (m / (1 - 0.9 ** (ep_i + 1))) / (np.sqrt(v / (1 - 0.999 ** (ep_i + 1))) + 1e-8)
    s = Xte @ w
    n_te = gte.max() + 1
    smax = np.full(n_te, -1e18); np.maximum.at(smax, gte, s)
    e = np.exp(s - smax[gte]); denom = np.bincount(gte, weights=e, minlength=n_te)
    return e / denom[gte]

def evaluate(eps_te, probs, grp):
    correct = []; conf = []
    idx = 0
    for i, ep in enumerate(eps_te):
        k = len(ep['candidates']); p = probs[idx:idx + k]; idx += k
        pred = ep['candidates'][int(np.argmax(p))]
        correct.append(1.0 if pred == ep['target'] else 0.0); conf.append(float(p.max()))
    correct = np.array(correct); conf = np.array(conf)
    # ECE 10 bins
    ece = 0.0
    for b in range(10):
        m = (conf >= b / 10) & (conf < (b + 1) / 10 if b < 9 else conf <= 1.0)
        if m.sum(): ece += m.mean() * abs(correct[m].mean() - conf[m].mean())
    abst = {}
    for th in [0.2, 0.3, 0.4, 0.5, 0.7]:
        m = conf >= th
        abst[str(th)] = dict(coverage=float(m.mean()),
                             accuracy=float(correct[m].mean()) if m.sum() else None, n=int(m.sum()))
    return dict(accuracy=float(correct.mean()), ece=float(ece), abstention=abst,
                correct=correct.tolist(), conf=conf.tolist())

def run_tier(name, eps_tr, eps_te, use_hand):
    ablations = {'context': CTX, 'gaze': GAZE, 'fused': CTX + GAZE}
    if use_hand:
        ablations = {'context': CTX, 'gaze': GAZE, 'hand': HAND,
                     'gaze+hand': GAZE + HAND, 'fused': CTX + GAZE + HAND}
    out = {}
    for h in HORIZONS:
        out[str(h)] = {}
        # build full feature matrices once per horizon
        all_feats = CTX + GAZE + (HAND if use_hand else [])
        Xtr, ytr, gtr = design(eps_tr, h, all_feats, use_hand)
        Xte, yte, gte = design(eps_te, h, all_feats, use_hand)
        for ab, feats in ablations.items():
            cols = [all_feats.index(f) for f in feats]
            p = fit_predict(Xtr[:, cols], ytr, gtr, Xte[:, cols], gte)
            ev = evaluate(eps_te, p, gte)
            out[str(h)][ab] = {k: ev[k] for k in ('accuracy', 'ece', 'abstention')}
            if ab == 'fused':
                c = np.array(ev['correct'])
                boots = [c[rng.integers(0, len(c), len(c))].mean() for _ in range(1000)]
                out[str(h)][ab]['ci95'] = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
            print(name, h, ab, round(ev['accuracy'], 4), flush=True)
    return out

def tier_stats(eps_tr, eps_te):
    def s(eps):
        cand = [len(e['candidates']) for e in eps]
        return dict(n=len(eps), takes=len(set(e['uid'] for e in eps)),
                    participants=len(set(e['participant'] for e in eps)),
                    cand_median=float(np.median(cand)),
                    chance_mean=float(np.mean([1 / c for c in cand])),
                    scenarios=dict(collections.Counter(e['scenario'] for e in eps).most_common()))
    return dict(train=s(eps_tr), test=s(eps_te))

results = dict(
    definition='keystep transition; candidates=distinct steps in take excl. previous',
    horizons=HORIZONS,
    tier_hand=dict(stats=tier_stats(train_hand, val_hand),
                   results=run_tier('hand', train_hand, val_hand, True)),
    tier_all=dict(stats=tier_stats(train_all, val_all),
                  results=run_tier('all', train_all, val_all, False)),
)
with open(os.path.expanduser('~/egoexo-analysis-results.json'), 'w') as f:
    json.dump(results, f, indent=1)
print('DONE')
