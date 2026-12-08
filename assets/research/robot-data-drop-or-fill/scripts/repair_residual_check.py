"""Why do some repaired steps still show more pose motion than the wrist camera saw?

For every real exclusion run (frames a..b that the pipeline drops from the smoother's measurements), compare the
gap with its untouched surroundings:

  v_gap   = |p[b+1] - p[a-1]| / ((b-a+2)/fps)   net speed across the gap, from the two good frames only
                                                (this is exactly what linear interpolation produces)
  v_nb    = median published speed over up to 10 untouched steps on each side
  f_gap   = median own-wrist flow over the steps a-1..b
  f_nb    = median own-wrist flow over the same neighbour steps

Reading:
  v_gap >> v_nb while f_gap ~ f_nb : the good frames on the two sides do not agree with each other (level shift:
                                     the pose jumped and stayed). No smoother can fix that; it turns the jump into a ramp.
  f_gap << f_nb while v_gap ~ v_nb : the camera saw less than its neighbours (blur / occlusion), so the camera
                                     reference itself is doubtful there.

Usage: python repair_residual_check.py <umi|corpus>
Output: results/repair_residual_<set>_runs.parquet
"""
import importlib.util, sys
import numpy as np, pandas as pd

S = "/mnt/mtrail-nas/starpilot-data"; OUT = S + "/qc-evidence-20261207/results"
spec = importlib.util.spec_from_file_location("inj", S + "/qc-evidence-20261207/scripts/repair_injection_test.py")
inj = importlib.util.module_from_spec(spec); spec.loader.exec_module(inj)
cp = inj.cp
NB = 10


def main(which):
    if which == "umi":
        t = pd.read_parquet("/home/leichengadmin/starpilot-qc/step_table_flow.parquet", columns=["episode", "frame", "arm", "ow_p90"]); t["ds"] = "umiSample"
    else:
        t = pd.read_parquet("/home/leichengadmin/starpilot-qc/step_table_corpus.parquet", columns=["ds", "episode", "frame", "arm", "ow_p90"])
    flow = {k: g.set_index("frame")["ow_p90"] for k, g in t.groupby(["ds", "episode", "arm"])}
    steps = pd.read_parquet(f"{OUT}/repair_camera_{which}_steps.parquet")
    steps = steps[steps.kind == "bad"].set_index(["ds", "ep", "arm", "frame"])
    rows = []
    for ds, root in inj.datasets(which):
        for ae in inj.load_arm_episodes(ds, root):
            key = (ds, ae["ep"], ae["arm"])
            if key not in flow or key not in steps.index.droplevel(3):
                continue
            p, q, fps = ae["p"], ae["q"], ae["fps"]; n = len(p)
            rep, dec, st = cp.process_episode_arm(p, q, fps)
            excl = st["excl_meas_mask"]
            f = flow[key].reindex(np.arange(n - 1)).values
            sp = np.linalg.norm(np.diff(p, axis=0), axis=1) * fps
            sps = np.linalg.norm(np.diff(rep, axis=0), axis=1) * fps
            good_step = ~excl[:-1] & ~excl[1:] & np.isfinite(f)
            sub = steps.loc[key]
            for a, b in inj.runs_of(excl):
                if a == 0 or b == n - 1:
                    continue
                L = b - a + 1
                left = [i for i in range(a - 1 - NB, a - 1) if i >= 0 and good_step[i]]
                right = [i for i in range(b + 1, b + 1 + NB) if i < n - 1 and good_step[i]]
                nb = left + right
                if len(left) < 3 or len(right) < 3:
                    continue
                gap = np.arange(a - 1, b + 1)
                fr = [i for i in gap if i in sub.index]
                if not fr:
                    continue
                ps = sub.loc[fr, "pct_sm"].values; pr = sub.loc[fr, "pct_raw"].values
                more = lambda x: float(np.mean((x < 0.05)))          # includes -1 (faster than any untouched step)
                D = float(np.linalg.norm(p[b + 1] - p[a - 1])); T = (L + 1) / fps
                v_nb = float(np.median(sp[nb]))
                rows.append(dict(ds=ds, ep=ae["ep"], arm=ae["arm"], a=int(a), run_len=int(L), n_steps=len(fr),
                                 v_gap=D / T, v_nb=v_nb, v_left=float(np.median(sp[left])), v_right=float(np.median(sp[right])),
                                 v_sm_max=float(sps[gap].max()), v_raw_max=float(np.nanmax(sp[gap])),
                                 f_gap=float(np.nanmedian(f[gap])), f_nb=float(np.median(f[nb])),
                                 excess_mm=float((D - v_nb * T) * 1e3), disp_mm=D * 1e3,
                                 more_sm=more(ps[np.isfinite(ps)]) if np.isfinite(ps).any() else np.nan,
                                 more_raw=more(pr[np.isfinite(pr)]) if np.isfinite(pr).any() else np.nan))
    df = pd.DataFrame(rows); df.to_parquet(f"{OUT}/repair_residual_{which}_runs.parquet")
    df["rv"] = (df.v_gap + 0.02) / (df.v_nb + 0.02); df["rf"] = (df.f_gap + 0.3) / (df.f_nb + 0.3)
    df["still"] = df.more_sm >= 0.5
    pd.set_option("display.width", 250)
    print(f"=== {which}: {len(df)} exclusion runs with untouched neighbours, {df.groupby(['ds', 'ep', 'arm']).ngroups} arm-episodes")
    print("runs where most steps still show more pose motion than the camera after repair:", int(df.still.sum()), f"({df.still.mean():.3f}); steps in them {int(df.n_steps[df.still].sum())} of {int(df.n_steps.sum())}")
    q = lambda x: [round(float(v), 2) for v in np.nanquantile(x, [0.25, 0.5, 0.75])]
    for name, g in (("still disagree", df[df.still]), ("agree after repair", df[~df.still & df.more_sm.notna()])):
        print(f"-- {name}: n={len(g)}  run_len med {g.run_len.median():.0f}")
        print("   net speed across gap / neighbour speed  (q25,med,q75):", q(g.rv))
        print("   camera flow in gap / neighbour flow                  :", q(g.rf))
        print("   v_gap m/s:", q(g.v_gap), " v_nb:", q(g.v_nb), " f_gap px:", q(g.f_gap), " f_nb:", q(g.f_nb))
        print("   excess displacement mm (net - neighbour speed x time):", q(g.excess_mm))
    s = df[df.still]
    cls = pd.Series(np.select([(s.rv > 1.5) & (s.rf > 0.67), (s.rv <= 1.5) & (s.rf <= 0.67), (s.rv > 1.5) & (s.rf <= 0.67)],
                              ["level shift (gap faster than neighbours, camera same)", "camera saw less than neighbours, pose speed same", "both"], "neither"))
    print("-- classification of the still-disagreeing runs (by runs / by steps):")
    for k in cls.unique():
        m = (cls == k).values
        print(f"   {k:58s} {m.mean():.3f} / {s.n_steps[m].sum() / s.n_steps.sum():.3f}   excess mm med {s.excess_mm[m].median():.1f}")
    o = df[~df.still & df.more_sm.notna()]
    print("   same rule applied to runs that agree after repair: level-shift share", round(float(((o.rv > 1.5) & (o.rf > 0.67)).mean()), 3),
          " camera-less share", round(float(((o.rv <= 1.5) & (o.rf <= 0.67)).mean()), 3))
    print("-- by run length (share of runs still disagreeing; median excess mm among them)")
    for lo, hi in inj.LEN_BINS:
        g = df[(df.run_len >= lo) & (df.run_len <= hi)]
        if len(g):
            print(f"   {lo}-{hi if hi < 1e5 else '+'}: n={len(g)} still={g.still.mean():.3f} excess_med={g.excess_mm[g.still].median():.1f} rv_med={g.rv[g.still].median():.2f} rf_med={g.rf[g.still].median():.2f}")


if __name__ == "__main__":
    main(sys.argv[1])
