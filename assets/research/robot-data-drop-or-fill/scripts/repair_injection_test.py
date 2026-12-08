"""Injection-recovery test of the smoothing repair in pooled-clean/clean_pool.py. NO MODEL, NO TRAINING.

Question: when a stretch of pose is bad, how close does the repair come to the true pose, and does
the batch smoother do better than plain linear interpolation?

Method
  1. Run the shipped pipeline (clean_pool.process_episode_arm, unchanged) on every published
     arm-episode. Its exclusion runs are the "defect library": for each run, the shape is the
     published position minus the straight line between the two good neighbours of the run.
     Components smaller than 5 mm are set to zero, so a shape says exactly which frames are bad.
  2. Hosts are stretches the shipped pipeline does not touch at all (no repair window within reach).
     There the published pose is taken as truth.
  3. A shape is added to a host stretch (or the pose is frozen there), the shipped pipeline is run on
     the whole arm-episode, and the output is compared with the truth.
  Compared on the same corrupted data:
     pipe      shipped flags + shipped smoother (what pooled-clean does)
     lin_det   shipped flags + linear interpolation over the excluded frames
     hold_det  shipped flags + hold the last good pose
     none      no repair
     sm_orc    smoother told exactly which frames are bad (separates detection from reconstruction)
     lin_orc   linear interpolation told exactly which frames are bad

Usage: python repair_injection_test.py <umi|corpus> [replicates=8] [workers=6]
Output: results/repair_injection_<set>_sites.parquet, results/repair_injection_<set>_library.parquet
"""
import glob, importlib.util, json, os, sys
import numpy as np, pandas as pd
import pyarrow.parquet as pq
from multiprocessing import Pool

S = "/mnt/mtrail-nas/starpilot-data"
OUT = S + "/qc-evidence-20261207/results"
spec = importlib.util.spec_from_file_location("clean_pool", S + "/pooled-clean/clean_pool.py")
cp = importlib.util.module_from_spec(spec); spec.loader.exec_module(cp)

DIL = 75                 # frames, the pipeline's +/-2.5 s at 30 fps
MIN_BAD_M = 0.005        # shape components below this are set to zero
LEN_BINS = [(1, 1), (2, 4), (5, 19), (20, 10 ** 6)]
FREEZE_LENS = [15, 30, 60, 120]
SITES_PER_REP = 12


def datasets(which):
    if which == "umi":
        return [("umiSample", S + "/umiSample")]
    out = []
    for r in sorted(glob.glob(S + "/validation-full-corpus/data/*")):
        ds = os.path.basename(r)
        if ds.startswith("mobile") or ds == "YAMGripper_Office_PhoneStand":
            continue
        out.append((ds, r))
    return out


def load_arm_episodes(ds, root):
    info = json.load(open(root + "/meta/info.json"))
    names = info["features"]["observation.state"]["names"]; fps = float(info.get("fps", 30))
    d = pd.concat([pq.read_table(f).to_pandas() for f in sorted(glob.glob(root + "/data/**/*.parquet", recursive=True))], ignore_index=True)
    st = np.stack(d["observation.state"].to_numpy()).astype(np.float64); ep = d["episode_index"].to_numpy()
    key = "pose_abs" if "arm1_pose_abs_x" in names else "pose"
    out = []
    for e in sorted(np.unique(ep)):
        idx = np.where(ep == e)[0]
        for arm in ("arm1", "arm2"):
            p = st[idx][:, [names.index(f"{arm}_{key}_{c}") for c in "xyz"]]
            q = st[idx][:, [names.index(f"{arm}_{key}_{c}") for c in ("qx", "qy", "qz", "qw")]]
            out.append(dict(ds=ds, ep=int(e), arm=arm, p=p, q=q, fps=fps))
    return out


def runs_of(mask):
    x = np.diff(np.r_[0, mask.astype(int), 0]); return list(zip(np.flatnonzero(x == 1), np.flatnonzero(x == -1) - 1))


def lerp_fill(p, bad):
    """Linear interpolation over bad frames from the nearest good frames on each side."""
    out = p.copy(); t = np.arange(len(p)); good = ~bad
    if good.sum() >= 2:
        for c in range(3):
            out[bad, c] = np.interp(t[bad], t[good], p[good, c])
    return out


def hold_fill(p, bad):
    out = p.copy(); last = None
    for i in range(len(p)):
        if bad[i]:
            if last is not None:
                out[i] = out[last]
        else:
            last = i
    return out


def baseline(ae):
    """Shipped pipeline on the published arm-episode: exclusion mask, repair windows, defect shapes."""
    p, q, fps = ae["p"], ae["q"], ae["fps"]
    rep, dec, st = cp.process_episode_arm(p, q, fps)
    excl = st["excl_meas_mask"]; frozen = st["frozen_mask"]
    win = np.zeros(len(p), bool)
    for lo, hi in cp.exclusion_runs(excl, DIL):
        win[lo:hi + 1] = True
    lib = []
    for a, b in runs_of(excl):
        if a == 0 or b == len(p) - 1 or frozen[a:b + 1].any() or not np.isfinite(p[a - 1:b + 2]).all():
            continue
        t = (np.arange(a, b + 1) - (a - 1)) / (b + 2 - a)
        d = p[a:b + 1] - (p[a - 1] + t[:, None] * (p[b + 1] - p[a - 1]))
        mag = np.linalg.norm(d, axis=1); d[mag < MIN_BAD_M] = 0.0
        nz = np.flatnonzero(mag >= MIN_BAD_M)
        if len(nz) == 0:
            lib.append(dict(ds=ae["ds"], ep=ae["ep"], arm=ae["arm"], a=int(a), run_len=int(b - a + 1), span=0, amp_mm=float(mag.max() * 1e3), d=None)); continue
        d = d[nz[0]:nz[-1] + 1]
        lib.append(dict(ds=ae["ds"], ep=ae["ep"], arm=ae["arm"], a=int(a), run_len=int(b - a + 1), span=int(len(d)), amp_mm=float(mag.max() * 1e3), d=d))
    return dict(excl=excl, win=win, lib=lib, frozen_runs=[int(b - a + 1) for a, b in runs_of(frozen)],
                n_repaired=int((dec == "repaired").sum()), thr_mm=float(cp.flag_arm(p, q, fps)["innov_thr_mm"]))


LIB = None          # set in main, inherited by workers (fork)
BASE = None
AES = None


def one_replicate(arg):
    k, rep_id = arg
    ae, base = AES[k], BASE[k]
    rng = np.random.default_rng(100000 * rep_id + k)
    p, q, fps = ae["p"], ae["q"], ae["fps"]; n = len(p)
    speed = np.r_[np.linalg.norm(np.diff(p, axis=0), axis=1) * fps, 0.0]
    occupied = base["win"].copy()                     # frames no injected window may touch
    sm7 = pd.Series(speed).rolling(7, center=True, min_periods=1).median().values
    fast_idx = np.flatnonzero(sm7 > 0.3)               # frames inside a reach: half the sites are centred on one
    sites = []
    for s in range(SITES_PER_REP):
        if rng.random() < 1 / 6:
            L = int(rng.choice(FREEZE_LENS)); kind = "freeze"; shape = None; src = -1
        else:
            lo, hi = LEN_BINS[rng.integers(len(LEN_BINS))]
            cand = [i for i, x in enumerate(LIB) if lo <= x["span"] <= hi]
            if not cand:
                continue
            src = int(rng.choice(cand)); shape = LIB[src]["d"]; L = len(shape); kind = "shape"
        want_fast = s % 2 == 1
        for attempt in range(40):
            if want_fast and len(fast_idx) and attempt < 30:
                a = int(rng.choice(fast_idx)) - L // 2
            else:
                a = int(rng.integers(DIL + 5, max(DIL + 6, n - L - DIL - 5)))
            b = a + L - 1
            if a < DIL + 5 or b + DIL + 5 >= n or occupied[a - DIL - 5:b + DIL + 6].any():
                continue
            occupied[a - DIL - 5:b + DIL + 6] = True
            sites.append(dict(a=a, b=b, kind=kind, shape=shape, src=src, fast=want_fast)); break
    if not sites:
        return []
    truth = p; cor = p.copy(); bad = np.zeros(n, bool)
    for s in sites:
        if s["kind"] == "freeze":
            cor[s["a"]:s["b"] + 1] = cor[s["a"] - 1]; bad[s["a"]:s["b"] + 1] = True
        else:
            cor[s["a"]:s["b"] + 1] += s["shape"]; bad[s["a"]:s["b"] + 1] = np.linalg.norm(s["shape"], axis=1) > 0
    rep, dec, st = cp.process_episode_arm(cor, q, fps)
    excl = st["excl_meas_mask"]
    methods = {"pipe": rep, "lin_det": lerp_fill(cor, excl), "hold_det": hold_fill(cor, excl), "none": cor}
    rows = []
    for s in sites:
        a, b = s["a"], s["b"]; lo, hi = a - DIL, b + DIL
        keep_orc = ~bad
        sm, status, _ = cp.smooth_window(cor, keep_orc, lo, hi)
        sm_orc = cor.copy()
        if sm is not None:
            sm_orc[lo:hi + 1] = sm
        m = dict(methods, sm_orc=sm_orc, lin_orc=lerp_fill(cor, bad))
        bw = np.zeros(n, bool); bw[a:b + 1] = bad[a:b + 1]             # corrupted frames of this site
        gw = np.zeros(n, bool); gw[lo:hi + 1] = True; gw &= ~bad        # good frames in this site's window
        inj = np.linalg.norm(cor[bw] - truth[bw], axis=1)
        row = dict(ds=ae["ds"], ep=ae["ep"], arm=ae["arm"], rep=rep_id, a=a, span=int(b - a + 1), n_bad=int(bw.sum()), kind=s["kind"],
                   src=s["src"], inj_mean_mm=float(inj.mean() * 1e3), inj_max_mm=float(inj.max() * 1e3),
                   host_speed=float(np.median(speed[max(a - 3, 0):b + 4])), host_speed_max=float(speed[max(a - 3, 0):b + 4].max()),
                   detected_frac=float(excl[bw].mean()), detected_any=bool(excl[bw].any()),
                   excluded_frac=float((dec[bw] == "excluded").mean()), repaired_frac=float((dec[bw] == "repaired").mean()),
                   n_good_excl=int(excl[gw].sum()), thr_mm=base["thr_mm"], want_fast=bool(s.get("fast", False)))
        for name, x in m.items():
            e = np.linalg.norm(x[bw] - truth[bw], axis=1) * 1e3
            row[f"{name}_mean_mm"] = float(e.mean()); row[f"{name}_max_mm"] = float(e.max())
        for name in ("pipe", "lin_det"):
            g = np.linalg.norm(m[name][gw] - truth[gw], axis=1) * 1e3
            row[f"{name}_good_max_mm"] = float(g.max()); row[f"{name}_good_gt5"] = int((g > 5).sum()); row[f"{name}_good_gt10"] = int((g > 10).sum())
        row["n_good"] = int(gw.sum())
        rows.append(row)
    return rows


if __name__ == "__main__":
    which = sys.argv[1]; R = int(sys.argv[2]) if len(sys.argv) > 2 else 8; W = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    AES = [ae for ds, root in datasets(which) for ae in load_arm_episodes(ds, root)]
    print(len(AES), "arm-episodes,", sum(len(a["p"]) for a in AES), "arm-frames", flush=True)
    with Pool(W) as pool:
        BASE = pool.map(baseline, AES)
    lib_all = [x for b in BASE for x in b["lib"]]
    libdf = pd.DataFrame([{k: v for k, v in x.items() if k != "d"} for x in lib_all])
    libdf.to_parquet(f"{OUT}/repair_injection_{which}_library.parquet")
    print("exclusion runs:", len(libdf), "| with a bad frame >=5 mm:", int((libdf.span > 0).sum()), "| frozen runs:", sum(len(b["frozen_runs"]) for b in BASE), flush=True)
    LIB = [x for x in lib_all if x["span"] > 0]
    # hosts: skip umiSample episode 7 (its shipped repair is an override, not the smoother)
    jobs = [(k, r) for k, ae in enumerate(AES) if not (ae["ds"] == "umiSample" and ae["ep"] == 7) for r in range(R)]
    with Pool(W) as pool:                                # fork: workers see LIB/BASE/AES
        rows = [x for part in pool.imap_unordered(one_replicate, jobs, chunksize=2) for x in part]
    df = pd.DataFrame(rows); df.to_parquet(f"{OUT}/repair_injection_{which}_sites.parquet")
    print(len(df), "injected sites written", flush=True)
