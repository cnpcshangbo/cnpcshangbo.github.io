"""Does the repaired pose agree with what the wrist camera saw, on the REAL defects? NO MODEL TRAINING.

There is no true pose for the real defects, so this is a consistency check, not an accuracy test.
Per arm-episode, on steps the shipped pipeline does not touch, fit
    log(wrist flow) ~ a + b*log(speed) + c*log(angular speed)
and record how far held-out untouched steps fall from the fit (cross-fitted on alternating 10 s
blocks). The 5-95 % range of those residuals is the "agreement band" of that arm-episode: 90 % of
good steps fall inside it by construction.
Then, on the steps that touch a frame the pipeline excluded from its measurements ("bad steps"),
compute the same residual three times, with the step speed taken from
    raw   the published pose,
    sm    the shipped smoother's output,
    lin   linear interpolation over the excluded frames,
(for umiSample episode 7 also `fused`, the verified reference the pool actually uses).
Residual below the band: the pose says more motion than the camera saw. Above: less.
A second model without the angular-speed term is reported too, because orientation is not repaired
and may be wrong on the same frames.

Usage: python repair_camera_check.py <umi|corpus>
Output: results/repair_camera_<set>_steps.parquet
"""
import importlib.util, sys
import numpy as np, pandas as pd

S = "/mnt/mtrail-nas/starpilot-data"; OUT = S + "/qc-evidence-20261207/results"
spec = importlib.util.spec_from_file_location("inj", S + "/qc-evidence-20261207/scripts/repair_injection_test.py")
inj = importlib.util.module_from_spec(spec); spec.loader.exec_module(inj)
cp = inj.cp
DIL = 75; BLOCK = 300


def design(speed, ang, with_ang):
    cols = [np.ones(len(speed)), np.log(speed + 0.01)]
    if with_ang:
        cols.append(np.log(ang + 0.02))
    return np.stack(cols, axis=1)


def main(which):
    if which == "umi":
        t = pd.read_parquet("/home/leichengadmin/starpilot-qc/step_table_flow.parquet", columns=["episode", "frame", "arm", "ow_p90"]); t["ds"] = "umiSample"
    else:
        t = pd.read_parquet("/home/leichengadmin/starpilot-qc/step_table_corpus.parquet", columns=["ds", "episode", "frame", "arm", "ow_p90"])
    flow = {k: g.set_index("frame")["ow_p90"] for k, g in t.groupby(["ds", "episode", "arm"])}
    ep7 = np.load(S + "/fusion-ep7/fused_ep7.npz")
    rows = []
    for ds, root in inj.datasets(which):
        for ae in inj.load_arm_episodes(ds, root):
            key = (ds, ae["ep"], ae["arm"])
            if key not in flow:
                continue
            p, q, fps = ae["p"], ae["q"], ae["fps"]; n = len(p)
            rep, dec, st = cp.process_episode_arm(p, q, fps)
            excl = st["excl_meas_mask"]
            win = np.zeros(n, bool); run_len = np.zeros(n, int)
            for lo, hi in cp.exclusion_runs(excl, DIL):
                win[lo:hi + 1] = True
            for a, b in inj.runs_of(excl):
                run_len[a:b + 1] = b - a + 1
            lin = inj.lerp_fill(p, excl)
            sp = lambda x: np.linalg.norm(np.diff(x, axis=0), axis=1) * fps
            qn, _ = cp.norm_quats(q); ang = cp.quat_angle(qn[:-1], qn[1:]) * fps
            f = flow[key].reindex(np.arange(n - 1)).values
            v = dict(raw=sp(p), sm=sp(rep), lin=sp(lin))
            if ds == "umiSample" and ae["ep"] == 7:
                v["fused"] = sp(ep7[f"{ae['arm']}_fused"])
            ok = np.isfinite(f) & np.isfinite(v["raw"]) & np.isfinite(ang)
            clean = ok & ~win[:-1] & ~win[1:]
            bad = ok & (excl[:-1] | excl[1:])
            if clean.sum() < 600 or bad.sum() == 0:
                continue
            y = np.log(f + 0.3); blk = (np.arange(n - 1) // BLOCK) % 2
            out = {}
            for tag, with_ang in (("sa", True), ("s", False)):
                X = design(v["raw"], ang, with_ang)
                ref = np.full(n - 1, np.nan)
                for h in (0, 1):                          # cross-fit: fit on one half of the blocks, score the other
                    tr, te = clean & (blk != h), clean & (blk == h)
                    if tr.sum() < 100 or te.sum() == 0:
                        continue
                    beta = np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]; ref[te] = y[te] - X[te] @ beta
                lo, hi = np.nanquantile(ref, [0.05, 0.95])
                beta = np.linalg.lstsq(X[clean], y[clean], rcond=None)[0]
                out[tag] = dict(lo=lo, hi=hi, beta=beta, ref_sd=float(np.nanstd(ref)))
            # Speed-matched percentile (no model): where does the observed flow fall among untouched steps of the
            # same arm-episode whose speed is within a factor 1.5 of this step's speed? Good steps give a uniform
            # percentile, so 90 % fall in [0.05, 0.95]. -1 = no untouched step is that fast.
            cs, cf, cb = v["raw"][clean], f[clean], (np.arange(n - 1) // BLOCK)[clean]
            lcs = np.log(cs + 0.01)

            def pct(speed, flow_obs, skip_block=None):
                m = np.abs(lcs - np.log(speed + 0.01)) < np.log(1.5)
                if skip_block is not None:
                    m &= cb != skip_block
                if m.sum() < 30:
                    return -1.0 if speed > cs.max() else np.nan
                return float((cf[m] < flow_obs).mean() + 0.5 * (cf[m] == flow_obs).mean())

            ci = np.flatnonzero(clean); rs = np.random.default_rng(ae["ep"] * 7 + (ae["arm"] == "arm2"))
            for i in rs.choice(ci, min(300, len(ci)), replace=False):      # calibration: untouched steps scored the same way
                rows.append(dict(ds=ds, ep=ae["ep"], arm=ae["arm"], frame=int(i), kind="clean", flow=float(f[i]), ang=float(ang[i]), speed_raw=float(v["raw"][i]),
                                 pct_raw=pct(v["raw"][i], f[i], skip_block=i // BLOCK)))
            idx = np.flatnonzero(bad)
            for i in idx:
                r = dict(kind="bad", ds=ds, ep=ae["ep"], arm=ae["arm"], frame=int(i), run_len=int(max(run_len[i], run_len[i + 1])), flow=float(f[i]), ang=float(ang[i]),
                         decision=str(dec[i + 1]), n_clean=int(clean.sum()))
                for name, s in v.items():
                    r[f"speed_{name}"] = float(s[i]); r[f"pct_{name}"] = pct(s[i], f[i])
                    for tag, with_ang in (("sa", True), ("s", False)):
                        o = out[tag]; res = y[i] - design(s[i:i + 1], ang[i:i + 1], with_ang)[0] @ o["beta"]
                        r[f"res_{tag}_{name}"] = float(res); r[f"pos_{tag}_{name}"] = int(-1 if res < o["lo"] else (1 if res > o["hi"] else 0))
                rows.append(r)
    df = pd.DataFrame(rows); df.to_parquet(f"{OUT}/repair_camera_{which}_steps.parquet")
    print(which, int((df.kind == "bad").sum()), "bad steps in", df[df.kind == "bad"].groupby(["ds", "ep", "arm"]).ngroups, "arm-episodes;", int((df.kind == "clean").sum()), "calibration steps")


if __name__ == "__main__":
    main(sys.argv[1])
