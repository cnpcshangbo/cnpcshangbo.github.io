"""Ego-Exo4D cooking object-contact tier.
Episode: atomic-description manipulation event whose direct object uniquely
matches a relations ego object (head-noun + modifier/direct-object rules,
audited 30/30 plausible), target different from previous matched object
(object switch), target box present in pre-window [t-2.6, t].
Candidates: relations ego objects (>=5 click-box frames) in take, excl. prev.
Features: gaze-to-real-box geometry (image plane), context, hand if present.
Official relations train/val split (participant-disjoint, verified) primary;
5-fold participant-group CV pooled as secondary.
"""
import json, os, glob, collections, math, csv, re, hashlib
import numpy as np

R = os.path.expanduser('~/egoexo-data')
HORIZONS = [-2.0, -1.5, -1.0, -0.56, -0.3, 0.0]
rng = np.random.default_rng(20261217)
COOK = {'Making Cucumber & Tomato Salad','Cooking an Omelet','Making Milk Tea',
 'Cooking Tomato & Eggs','Cooking Noodles','Making Sesame-Ginger Asian Salad',
 'Cooking Scrambled Eggs','Making Coffee latte','Making Chai Tea','Cooking Pasta',
 'Cooking Sushi Rolls','Making Greek Salad'}
VERBS = {'pick','picks','grab','grabs','hold','holds','place','places','put','puts','take','takes','move','moves','lift','lifts','open','opens','close','closes','pour','pours','cut','cuts','chop','chops','stir','stirs','mix','mixes','wash','washes','wipe','wipes','peel','peels','crack','cracks','add','adds','remove','removes','carry','carries','set','sets','use','uses','touch','touches','reach','reaches','turn','turns','shake','shakes','squeeze','squeezes','press','presses','break','breaks','tear','tears','spread','spreads','scoop','scoops','serve','serves','drop','drops','throw','throws','slide','slides','push','pushes','pull','pulls','flip','flips','roll','rolls','grate','grates','slice','slices','rinse','rinses','drain','drains','cover','covers','uncover','uncovers','unwrap','unwraps','fill','fills','empty','empties','strain','strains','beat','beats','whisk','whisks','fold','folds','arrange','arranges','adjust','adjusts','check','checks','dispose','disposes','clean','cleans','dry','dries','heat','heats','boil','boils','fry','fries','bake','bakes','season','seasons','taste','tastes','drink','drinks','eat','eats','give','gives','show','shows','point','points','wave','waves','clap','claps'}
STOP = {'a','an','the','with','her','his','left','right','hand','hands','both','on','in','from','to','of','and','c','kitchen','countertop','counter','surface','into','onto','over','under','at','by','for','it','its','this','that'}
SYN = {'steel':'stainless','skillet':'pan','pot':'saucepan','saucepan':'pot','chopping':'cutting','cutting':'chopping','pack':'package','package':'pack','crate':'carton','carton':'crate','towel':'napkin','napkin':'towel','spatula':'turner','turner':'spatula','mug':'cup','cup':'mug'}
COLORS = {'white','black','red','blue','green','yellow','pink','brown','orange','purple','gray','grey','silver','golden','clear','transparent','stainless','steel','wooden','plastic','glass','ceramic','metal','mini','small','large','big','fresh','diced','chopped','ground','grounded','fine','mesh','nonstick','electric','olive','sesame','soy','salt','sugar','coffee','tea','egg','tomato','onion','garlic','pepper','chili','vegetable','fruit','food','kitchen','dining','gas','hot','cold','raw','cooked','boiled','fried','scrambled','sliced','cut','whole','half','empty','full','new','other','same','first','second','last','main','side','top','bottom','front','back','inner','outer','upper','lower','long','short','thin','thick','flat','round','square','deep','shallow','heavy','light','soft','hard','dry','wet','clean','dirty','used','unused','open','closed'}
SKIP = {'a','an','the','up','out','off','her','his','left','right','both','another','some','more','this','that','these','those','its','their','my','your','one','two','three','few','little','bit','piece','pieces','bunch','pair','set','group','lot','lots','kind','type','sort','part','parts','side','end','ends','top','bottom'}
GENERIC = {'container','pack','package','bottle','box','bag','crate','carton','jar','can','tray','plate','bowl','pot','pan','board','knife','spoon','fork','cup','mug','glass'}

def norm_name(n):
    return re.sub(r'_\d+$','',n.lower()).replace('_',' ').strip()
def raw_tokens(s): return re.findall(r'[a-z]+', s.lower())

def match_objects(text, objs):
    tk = raw_tokens(text); tkset = set(tk)
    verb_pos = [i for i,w in enumerate(tk) if w in VERBS]
    if not verb_pos: return []
    v0 = verb_pos[0]; out = []
    for raw, nm in objs.items():
        ot = [w for w in nm.split() if w not in STOP]
        if not ot: continue
        head = ot[-1]; heads = {head, SYN.get(head, head)}
        pos = [i for i,w in enumerate(tk) if w in heads and i > v0]
        if not pos: continue
        p = pos[0]
        if p - v0 > 8: continue
        cand_mods = set(ot[:-1]); cand_exp = cand_mods | {SYN.get(w,w) for w in cand_mods}
        between = tk[v0+1:p]
        if any(w not in SKIP and w not in COLORS and w not in cand_exp for w in between):
            continue
        text_mods = {w for w in between if w in COLORS}
        if text_mods and cand_mods and not (text_mods & cand_exp): continue
        if head in GENERIC and not cand_mods and text_mods: continue
        if head in GENERIC and cand_mods and not (cand_exp & tkset): continue
        score = 2 if all(w in tkset or SYN.get(w,w) in tkset for w in ot) else (1 if text_mods & cand_exp else 0)
        out.append((raw, score))
    if not out: return []
    best = max(s for _,s in out)
    return [r for r,s in out if s == best]

takes = {t['take_uid']: t for t in json.load(open(R+'/takes.json'))}

# gaze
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
            ts.append(int(row['frame_num'])/10.0)
            xs.append(float(row['x'])/1408.0); ys.append(float(row['y'])/1408.0)
    t = np.array(ts); x = np.array(xs); y = np.array(ys)
    ok = (x>=-0.2)&(x<=1.2)&(y>=-0.2)&(y<=1.2)
    arr = (t[ok], x[ok], y[ok])
    gaze_cache[take_name] = arr
    return arr

# hand wrists
hand_files = {}
for split in ['train','val']:
    for f in glob.glob(f'{R}/annotations/ego_pose/{split}/hand/annotation/*.json'):
        hand_files[os.path.basename(f)[:-5]] = f
hand_cache = {}
def hand_wrists(uid):
    if uid in hand_cache: return hand_cache[uid]
    if uid not in hand_files:
        hand_cache[uid] = None; return None
    d = json.load(open(hand_files[uid])); pts = []
    for fr, ents in d.items():
        t = int(fr)/30.0
        for e in ents:
            a = e.get('annotation2D',{}).get('aria01',{})
            for j in ('left_wrist','right_wrist'):
                if j in a:
                    x,y = a[j]['x']/1408.0, a[j]['y']/1408.0
                    if 0<=x<=1 and 0<=y<=1: pts.append((t,x,y))
    pts.sort(); hand_cache[uid] = pts
    return pts

def build_episodes(split):
    rel = json.load(open(f'{R}/annotations/relations_{split}.json'))['annotations']
    at = json.load(open(f'{R}/annotations/atomic_descriptions_{split}.json'))['annotations']
    eps = []
    for u, v in rel.items():
        if v.get('scenario') not in COOK or u not in at or u not in takes: continue
        objs = {}; boxes = {}
        for name, cams in v['object_masks'].items():
            ego = [c for c in cams if re.fullmatch(r'aria\d+_214-1', c)]
            if not ego: continue
            c = max(ego, key=lambda c: len(cams[c].get('annotation',{})))
            bl = []
            for fr, m in cams[c]['annotation'].items():
                cl = m.get('intSegClicks') or {}
                if isinstance(cl,dict) and cl.get('upperLeft') and cl.get('bottomRight'):
                    ul, br = cl['upperLeft'][0], cl['bottomRight'][0]
                    bl.append((int(fr)/30.0, (ul['x']+br['x'])/2/1408.0, (ul['y']+br['y'])/2/1408.0,
                               abs(br['x']-ul['x'])/1408.0, abs(br['y']-ul['y'])/1408.0))
            if len(bl) >= 5:
                objs[name] = norm_name(name); boxes[name] = sorted(bl)
        if len(objs) < 3: continue
        raw_events = []
        for annot in at[u]:
            descs = sorted(annot['descriptions'], key=lambda d: d['timestamp'])
            prev = None
            for d in descs:
                if not (set(raw_tokens(d['text'])) & VERBS): continue
                matched = match_objects(d['text'], objs)
                if len(matched) != 1: continue
                tgt = matched[0]; t = d['timestamp']
                if tgt == prev: continue
                if t >= 2.6: raw_events.append((t, tgt))
                prev = tgt
        raw_events.sort(); kept = []
        for t, tgt in raw_events:
            if kept and kept[-1][1] == tgt: continue
            kept.append((t, tgt))
        seen = collections.Counter(); last_t = {}; prev = None
        for t, tgt in kept:
            if any(t-2.6 <= b[0] <= t for b in boxes[tgt]):
                # primary: visible candidates only (box in pre-window), excl prev
                cands = [o for o in objs if o != prev
                         and any(t-2.6 <= b[0] <= t for b in boxes[o])]
                if len(cands) >= 3 and tgt in cands:
                    eps.append(dict(uid=u, take_name=v['take_name'], scenario=v['scenario'],
                                    participant=takes[u]['participant_uid'], t=t,
                                    prev=objs[prev] if prev else None, target=tgt,
                                    target_name=objs[tgt], candidates=cands,
                                    cand_names={o: objs[o] for o in cands},
                                    boxes=boxes, seen=dict(seen), last_t=dict(last_t),
                                    seen_names=dict(collections.Counter(
                                        {objs[k]: val for k, val in seen.items()}))))
            seen[tgt] += 1; last_t[tgt] = t; prev = tgt
    return eps

train_eps = build_episodes('train'); val_eps = build_episodes('val')
print('episodes train/val', len(train_eps), len(val_eps),
      'takes', len(set(e['uid'] for e in train_eps)), len(set(e['uid'] for e in val_eps)),
      'participants', len(set(e['participant'] for e in train_eps)),
      len(set(e['participant'] for e in val_eps)),
      'overlap', len(set(e['participant'] for e in train_eps) & set(e['participant'] for e in val_eps)),
      flush=True)
# hand availability
for nm, eps in [('train',train_eps),('val',val_eps)]:
    n = 0
    for ep in eps:
        pts = hand_wrists(ep['uid'])
        if pts and any(ep['t']-2.6 <= p[0] <= ep['t'] for p in pts): n += 1
    print('hand-window episodes', nm, n, '/', len(eps), flush=True)

def box_at(bl, t):
    """interpolated (cx,cy,w,h) or None; bracket gap<=2.5s or nearest<=1.25s"""
    ts = [b[0] for b in bl]
    i = np.searchsorted(ts, t)
    cands = []
    if i < len(bl): cands.append(bl[i])
    if i > 0: cands.append(bl[i-1])
    if i > 0 and i < len(bl) and bl[i][0]-bl[i-1][0] <= 2.5:
        a, b = bl[i-1], bl[i]; f = (t-a[0])/max(b[0]-a[0],1e-9)
        return tuple(a[k]+f*(b[k]-a[k]) for k in range(1,5))
    if cands:
        b = min(cands, key=lambda b: abs(b[0]-t))
        if abs(b[0]-t) <= 1.25: return b[1:]
    return None

def ctx_stats(eps):
    trans = collections.defaultdict(collections.Counter)
    scen = collections.defaultdict(collections.Counter)
    for ep in eps:
        if ep['prev']: trans[ep['prev']][ep['target_name']] += 1
        scen[ep['scenario']][ep['target_name']] += 1
    return trans, scen

CTX = ['log_trans','log_scen_freq','seen_sofar','count_sofar','recency']
GAZE = ['dwell_in','dwell_near','neg_mean_dist','neg_min_dist','neg_recent_dist',
        'dist_trend','box_present','box_area','neg_ecc']
HAND = ['hand_neg_mean_dist','hand_neg_min_dist','hand_present']

def ep_features(ep, h, trans, scen):
    t_end = ep['t'] + h; t0 = ep['t'] - 2.6
    arr = gaze_array(ep['take_name'])
    if arr is not None:
        gt, gx, gy = arr
        i0 = np.searchsorted(gt, t0); i1 = np.searchsorted(gt, t_end, 'right')
        gt, gx, gy = gt[i0:i1], gx[i0:i1], gy[i0:i1]
    else:
        gt = gx = gy = np.array([])
    wrists = hand_wrists(ep['uid']) or []
    wrists = [(t,x,y) for t,x,y in wrists if t0 <= t <= t_end]
    prev_tot = sum(trans[ep['prev']].values()) if ep['prev'] else 0
    scen_tot = sum(scen[ep['scenario']].values())
    rows = []
    for c in ep['candidates']:
        nm = ep['cand_names'][c]; f = {}
        f['log_trans'] = math.log((trans[ep['prev']][nm]+0.1)/(prev_tot+0.1*30)) if ep['prev'] else math.log(0.1/(0.1*30))
        f['log_scen_freq'] = math.log((scen[ep['scenario']][nm]+0.1)/(scen_tot+0.1*30))
        f['seen_sofar'] = 1.0 if ep['seen'].get(c,0) > 0 else 0.0
        f['count_sofar'] = math.log1p(ep['seen'].get(c,0))
        f['recency'] = 1.0/(1.0+(ep['t']-ep['last_t'][c])) if c in ep['last_t'] else 0.0
        bl = ep['boxes'][c]
        dists = []; inside = 0; near = 0; present = 0; areas = []; eccs = []
        recent = []
        for t, x, y in zip(gt, gx, gy):
            b = box_at(bl, t)
            if b is None: continue
            present += 1
            cx, cy, w, hh = b
            d = math.hypot(x-cx, y-cy); dists.append(d)
            if abs(x-cx) <= w/2 and abs(y-cy) <= hh/2: inside += 1
            if d < 0.1: near += 1
            areas.append(w*hh); eccs.append(math.hypot(cx-0.5, cy-0.5))
            if t >= t_end-0.56: recent.append(d)
        n = max(len(gt), 1)
        f['box_present'] = present/n
        f['dwell_in'] = inside/n; f['dwell_near'] = near/n
        if dists:
            half = max(len(dists)//2, 1)
            f['neg_mean_dist'] = -float(np.mean(dists))
            f['neg_min_dist'] = -float(np.min(dists))
            f['neg_recent_dist'] = -float(np.mean(recent)) if recent else -float(np.mean(dists))
            f['dist_trend'] = float(np.mean(dists[:half]) - np.mean(dists[half:])) if len(dists) > 1 else 0.0
            f['box_area'] = float(np.mean(areas)); f['neg_ecc'] = -float(np.mean(eccs))
        else:
            f['neg_mean_dist'] = f['neg_min_dist'] = f['neg_recent_dist'] = -0.7
            f['dist_trend'] = 0.0; f['box_area'] = 0.0; f['neg_ecc'] = -0.5
        hd = []
        for t, x, y in wrists:
            b = box_at(bl, t)
            if b: hd.append(math.hypot(x-b[0], y-b[1]))
        f['hand_present'] = 1.0 if hd else 0.0
        f['hand_neg_mean_dist'] = -float(np.mean(hd)) if hd else -0.7
        f['hand_neg_min_dist'] = -float(np.min(hd)) if hd else -0.7
        rows.append(f)
    return rows

def design(eps, h, feat_names, trans, scen):
    X, y, grp = [], [], []
    for i, ep in enumerate(eps):
        rows = ep_features(ep, h, trans, scen)
        for j, c in enumerate(ep['candidates']):
            X.append([rows[j][k] for k in feat_names])
            y.append(1.0 if c == ep['target'] else 0.0); grp.append(i)
    return np.array(X), np.array(y), np.array(grp)

def fit_predict(Xtr, ytr, gtr, Xte, gte, l2=0.01, epochs=400):
    mu, sd = Xtr.mean(0), Xtr.std(0)+1e-9
    Xtr = (Xtr-mu)/sd; Xte = (Xte-mu)/sd
    w = np.zeros(Xtr.shape[1]); m = np.zeros_like(w); v = np.zeros_like(w)
    n_grp = gtr.max()+1
    for ep_i in range(epochs):
        s = Xtr @ w
        smax = np.full(n_grp, -1e18); np.maximum.at(smax, gtr, s)
        e = np.exp(s-smax[gtr]); denom = np.bincount(gtr, weights=e, minlength=n_grp)
        p = e/denom[gtr]
        grad = Xtr.T @ (p-ytr)/n_grp + l2*w
        m = 0.9*m+0.1*grad; v = 0.999*v+0.001*grad**2
        w -= 0.05*(m/(1-0.9**(ep_i+1)))/(np.sqrt(v/(1-0.999**(ep_i+1)))+1e-8)
    s = Xte @ w; n_te = gte.max()+1
    smax = np.full(n_te, -1e18); np.maximum.at(smax, gte, s)
    e = np.exp(s-smax[gte]); denom = np.bincount(gte, weights=e, minlength=n_te)
    return e/denom[gte]

def evaluate(eps_te, probs):
    correct, conf, idx = [], [], 0
    for ep in eps_te:
        k = len(ep['candidates']); p = probs[idx:idx+k]; idx += k
        correct.append(1.0 if ep['candidates'][int(np.argmax(p))] == ep['target'] else 0.0)
        conf.append(float(p.max()))
    correct = np.array(correct); conf = np.array(conf)
    ece = 0.0
    for b in range(10):
        m = (conf >= b/10) & (conf < (b+1)/10 if b < 9 else conf <= 1.0)
        if m.sum(): ece += m.mean()*abs(correct[m].mean()-conf[m].mean())
    abst = {}
    for th in [0.2,0.3,0.4,0.5,0.7]:
        m = conf >= th
        abst[str(th)] = dict(coverage=float(m.mean()),
                             accuracy=float(correct[m].mean()) if m.sum() else None, n=int(m.sum()))
    boots = [correct[rng.integers(0,len(correct),len(correct))].mean() for _ in range(1000)]
    return dict(accuracy=float(correct.mean()), ece=float(ece), abstention=abst,
                ci95=[float(np.percentile(boots,2.5)), float(np.percentile(boots,97.5))])

GAZE_CORE = ['dwell_in','dwell_near','neg_mean_dist','neg_min_dist','neg_recent_dist','dist_trend']
ABL = {'context': CTX, 'gaze': GAZE, 'gaze_core': GAZE_CORE, 'fused': CTX+GAZE,
       'fused_core': CTX+GAZE_CORE, 'gaze+hand': GAZE+HAND, 'fused+hand': CTX+GAZE+HAND}
ALLF = CTX+GAZE+HAND

def run_split(eps_tr, eps_te, label):
    trans, scen = ctx_stats(eps_tr); out = {}
    for h in HORIZONS:
        out[str(h)] = {}
        Xtr, ytr, gtr = design(eps_tr, h, ALLF, trans, scen)
        Xte, yte, gte = design(eps_te, h, ALLF, trans, scen)
        for ab, feats in ABL.items():
            cols = [ALLF.index(f) for f in feats]
            p = fit_predict(Xtr[:,cols], ytr, gtr, Xte[:,cols], gte)
            ev = evaluate(eps_te, p); out[str(h)][ab] = ev
            print(label, h, ab, round(ev['accuracy'],4), flush=True)
    return out

def stats(eps):
    cand = [len(e['candidates']) for e in eps]
    return dict(n=len(eps), takes=len(set(e['uid'] for e in eps)),
                participants=len(set(e['participant'] for e in eps)),
                cand_median=float(np.median(cand)),
                chance_mean=float(np.mean([1/c for c in cand])),
                scenarios=dict(collections.Counter(e['scenario'] for e in eps).most_common()))

# descriptive gaze geometry at -0.56
trans, scen = ctx_stats(train_eps)
desc = {}
for nm, eps in [('train',train_eps),('val',val_eps)]:
    td, od, tw, ow = [], [], [], []
    for ep in eps:
        rows = ep_features(ep, -0.56, trans, scen)
        for j, c in enumerate(ep['candidates']):
            if c == ep['target']:
                td.append(-rows[j]['neg_mean_dist']); tw.append(rows[j]['dwell_in'])
            else:
                od.append(-rows[j]['neg_mean_dist']); ow.append(rows[j]['dwell_in'])
    desc[nm] = dict(target_mean_dist=float(np.median(td)), other_mean_dist=float(np.median(od)),
                    target_dwell_in=float(np.median(tw)), other_dwell_in=float(np.median(ow)),
                    target_dwell_mean=float(np.mean(tw)), other_dwell_mean=float(np.mean(ow)))
print('descriptive', desc, flush=True)

results = dict(
    definition='cooking atomic-description manipulation object-switch; candidates=visible relations ego objects (box in pre-window) excl prev, >=3; target box in pre-window',
    horizons=HORIZONS, descriptive=desc,
    official=dict(train=stats(train_eps), test=stats(val_eps),
                  results=run_split(train_eps, val_eps, 'official')),
)
# pooled participant-group 5-fold CV
all_eps = train_eps + val_eps
def fold_of(part):
    return int(hashlib.md5(str(part).encode()).hexdigest(), 16) % 5
cv = {str(h): {ab: [] for ab in ABL} for h in HORIZONS}
for k in range(5):
    te = [e for e in all_eps if fold_of(e['participant']) == k]
    tr = [e for e in all_eps if fold_of(e['participant']) != k]
    if not te: continue
    res = run_split(tr, te, f'cv{k}')
    for h in HORIZONS:
        for ab in ABL:
            cv[str(h)][ab].append(dict(n=len(te), accuracy=res[str(h)][ab]['accuracy'],
                                       ece=res[str(h)][ab]['ece']))
cv_summary = {}
for h in HORIZONS:
    cv_summary[str(h)] = {}
    for ab in ABL:
        rows = cv[str(h)][ab]; n = sum(r['n'] for r in rows)
        cv_summary[str(h)][ab] = dict(
            accuracy=float(sum(r['accuracy']*r['n'] for r in rows)/n),
            ece=float(sum(r['ece']*r['n'] for r in rows)/n), n=n, folds=rows)
results['cv5'] = dict(stats=stats(all_eps), results=cv_summary)
with open(os.path.expanduser('~/cooking-results.json'),'w') as f:
    json.dump(results, f, indent=1)
print('DONE')
