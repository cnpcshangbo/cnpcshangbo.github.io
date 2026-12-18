"""Extract aria01 wrist points from automatic (pseudo-GT) hand files to a small cache;
compare against manual GT on intersection takes."""
import json, os, glob, collections
from multiprocessing import Pool
import numpy as np
R = os.path.expanduser('~/egoexo-data')

def wrist_pts(path):
    d = json.load(open(path))
    pts = []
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
    return pts

def job(args):
    uid, path = args
    try:
        return uid, wrist_pts(path)
    except Exception as e:
        return uid, ('ERR', str(e))

if __name__ == '__main__':
    auto = {}
    for split in ['train', 'val']:
        for f in glob.glob(f'{R}/annotations/ego_pose/{split}/hand/automatic/*.json'):
            auto[os.path.basename(f)[:-5]] = f
    with Pool(16) as pool:
        res = dict(pool.imap_unordered(job, sorted(auto.items()), chunksize=4))
    errs = {k: v for k, v in res.items() if v and v[0] == 'ERR'}
    print('extracted', len(res), 'errors', len(errs), list(errs.items())[:3], flush=True)
    np.savez_compressed(os.path.expanduser('~/pseudo_wrist_cache.npz'),
                        **{k: np.array(v, dtype=np.float32).reshape(-1, 3) for k, v in res.items() if not (v and v[0] == 'ERR')})
    # manual comparison on intersection: per-time centroid distance + correlation
    manual = {}
    for split in ['train', 'val']:
        for f in glob.glob(f'{R}/annotations/ego_pose/{split}/hand/annotation/*.json'):
            manual[os.path.basename(f)[:-5]] = f
    inter = sorted(set(auto) & set(manual))
    dists, corrs, ncomp = [], [], 0
    for uid in inter:
        mp = wrist_pts(manual[uid])
        ap = res.get(uid) or []
        if not mp or not ap or ap[0] == 'ERR': continue
        def cent(pts):
            c = collections.defaultdict(list)
            for t, x, y in pts: c[round(t, 2)].append((x, y))
            return {t: np.mean(v, axis=0) for t, v in c.items()}
        cm, ca = cent(mp), cent(ap)
        common = sorted(set(cm) & set(ca))
        if len(common) < 10: continue
        ncomp += 1
        M = np.array([cm[t] for t in common]); A = np.array([ca[t] for t in common])
        dists.extend(np.hypot(M[:, 0] - A[:, 0], M[:, 1] - A[:, 1]).tolist())
        if M.std() > 1e-6 and A.std() > 1e-6:
            corrs.append(float(np.corrcoef(M[:, 0], A[:, 0])[0, 1]))
            corrs.append(float(np.corrcoef(M[:, 1], A[:, 1])[0, 1]))
    dists = np.array(dists); corrs = np.array(corrs)
    stats = dict(auto_takes=len(auto), errors=len(errs), intersection_takes=len(inter),
                 compared_takes=ncomp, compared_points=int(len(dists)),
                 centroid_dist_median=float(np.median(dists)) if len(dists) else None,
                 centroid_dist_p90=float(np.percentile(dists, 90)) if len(dists) else None,
                 coord_corr_median=float(np.median(corrs)) if len(corrs) else None)
    print(json.dumps(stats, indent=1))
    json.dump(stats, open(os.path.expanduser('~/pseudo_extract_stats.json'), 'w'), indent=1)
