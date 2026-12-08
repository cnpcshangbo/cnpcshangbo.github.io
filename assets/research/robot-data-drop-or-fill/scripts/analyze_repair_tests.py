"""Summaries for repair_injection_test.py (A) and repair_camera_check.py (B). ANALYSIS ONLY.

Usage: python analyze_repair_tests.py <umi|corpus>
Output: results/repair_tests_<set>.json and a printed table.
Intervals: bootstrap over host arm-episodes (2,000 draws), 2.5-97.5 %.
"""
import json, os, sys
import numpy as np, pandas as pd

R = "/mnt/mtrail-nas/starpilot-data/qc-evidence-20261207/results"
which = sys.argv[1]; rng = np.random.default_rng(0)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)


def boot(df, fn, n=2000):
    keys = df["ae"].unique(); groups = {k: g for k, g in df.groupby("ae")}
    vals = []
    for _ in range(n):
        s = pd.concat([groups[k] for k in rng.choice(keys, len(keys))])
        vals.append(fn(s))
    return [float(np.nanpercentile(vals, 2.5)), float(np.nanpercentile(vals, 97.5))]


out = {}
d = pd.read_parquet(f"{R}/repair_injection_{which}_sites.parquet")
d["ae"] = d.ds + "/" + d.ep.astype(str) + "/" + d.arm
d["bin"] = np.where(d.kind == "freeze", "freeze", pd.cut(d.span, [0, 1, 4, 19, 1e6], labels=["1", "2-4", "5-19", "20+"]).astype(str))
d["spd"] = pd.cut(d.host_speed, [-1, 0.05, 0.3, 1e3], labels=["still", "slow", "fast"]).astype(str)
d["amp"] = pd.cut(d.inj_max_mm, [0, 20, 100, 1e9], labels=["<20mm", "20-100mm", ">100mm"]).astype(str)
A = {"sites": int(len(d)), "host_arm_episodes": int(d.ae.nunique()), "distinct_shapes": int(d[d.src >= 0].src.nunique())}
tab = []
for b in ["1", "2-4", "5-19", "20+", "freeze"]:
    for spd in ["all", "still", "slow", "fast"]:
        g = d[(d.bin == b)] if spd == "all" else d[(d.bin == b) & (d.spd == spd)]
        if len(g) < 30:
            continue
        r = dict(gap=b, host=spd, n=int(len(g)), shapes=int(g[g.src >= 0].src.nunique()), bad_frames_median=float(g.n_bad.median()),
                 injected_mm=float(g.none_mean_mm.median()), detected_all=float((g.detected_frac == 1).mean()), detected_none=float((~g.detected_any).mean()),
                 dropped=float((g.excluded_frac > 0).mean()))
        for m in ("pipe", "lin_det", "hold_det", "sm_orc", "lin_orc"):
            r[f"{m}_med"] = float(g[f"{m}_mean_mm"].median()); r[f"{m}_p90"] = float(g[f"{m}_mean_mm"].quantile(0.9))
        fn = lambda s: float((s.pipe_mean_mm - s.lin_det_mean_mm).median())
        r["pipe_minus_lin_med"] = fn(g); r["pipe_minus_lin_ci"] = boot(g, fn)
        fn2 = lambda s: float((s.sm_orc_mean_mm - s.lin_orc_mean_mm).median())
        r["orc_sm_minus_lin_med"] = fn2(g); r["orc_sm_minus_lin_ci"] = boot(g, fn2)
        r["pipe_le5mm"] = float((g.pipe_mean_mm <= 5).mean()); r["lin_le5mm"] = float((g.lin_det_mean_mm <= 5).mean())
        r["pipe_better_than_none"] = float((g.pipe_mean_mm < g.none_mean_mm).mean())
        r["pipe_good_gt5_sites"] = float((g.pipe_good_gt5 > 0).mean()); r["pipe_good_gt10_sites"] = float((g.pipe_good_gt10 > 0).mean())
        r["pipe_good_max_p99"] = float(g.pipe_good_max_mm.quantile(0.99)); r["lin_good_gt10_sites"] = float((g.lin_det_good_gt10 > 0).mean())
        tab.append(r)
A["table"] = tab
# detection by injected amplitude (how big must a defect be to be caught)
A["detection_by_amplitude"] = [dict(amp=a, gap=b, n=int(len(g)), detected_all=float((g.detected_frac == 1).mean()), detected_none=float((~g.detected_any).mean()))
                               for (a, b), g in d[d.kind == "shape"].groupby(["amp", "bin"]) if len(g) >= 30]
A["good_frames"] = dict(total=int(d.n_good.sum()), moved_gt5=int(d.pipe_good_gt5.sum()), moved_gt10=int(d.pipe_good_gt10.sum()),
                        lin_moved_gt10=int(d.lin_det_good_gt10.sum()), good_frames_excluded_from_meas=int(d.n_good_excl.sum()))
out["A_injection"] = A
T = pd.DataFrame(tab)
print("=== A. injection-recovery,", which, "| sites", len(d), "| host arm-episodes", d.ae.nunique())
print(T[["gap", "host", "n", "shapes", "injected_mm", "detected_all", "detected_none", "dropped", "pipe_med", "lin_det_med", "hold_det_med", "sm_orc_med", "lin_orc_med", "pipe_p90", "lin_det_p90"]].round(2).to_string(index=False))
print(T[["gap", "host", "pipe_minus_lin_med", "pipe_minus_lin_ci", "orc_sm_minus_lin_med", "orc_sm_minus_lin_ci", "pipe_le5mm", "lin_le5mm", "pipe_better_than_none", "pipe_good_gt10_sites", "lin_good_gt10_sites", "pipe_good_max_p99"]].round(2).to_string(index=False))
print(pd.DataFrame(A["detection_by_amplitude"]).round(2).to_string(index=False)); print(A["good_frames"])

f = f"{R}/repair_camera_{which}_steps.parquet"
if os.path.exists(f):
    allc = pd.read_parquet(f); allc["ae"] = allc.ds + "/" + allc.ep.astype(str) + "/" + allc.arm
    cal = allc[allc.kind == "clean"]; c = allc[allc.kind == "bad"].copy()
    c["bin"] = pd.cut(c.run_len, [0, 1, 4, 19, 1e6], labels=["1", "2-4", "5-19", "20+"]).astype(str)

    def cls(p):       # speed-matched percentile -> -1 pose shows more motion than the camera, 0 agrees, 1 less, nan unscored
        return np.where(np.isnan(p), np.nan, np.where((p < 0.05), -1.0, np.where(p > 0.95, 1.0, 0.0)))
    for v in ("raw", "sm", "lin") + (("fused",) if "pct_fused" in c.columns else ()):
        c[f"k_{v}"] = cls(c[f"pct_{v}"].values)
    calk = cls(cal.pct_raw.values)
    B = {"bad_steps": int(len(c)), "arm_episodes": int(c.ae.nunique()),
         "calibration": dict(n=int(len(cal)), inside=float(np.nanmean(calk == 0)), unscored=float(np.isnan(calk).mean()),
                             inside_speed_0p3_1p0=float(np.nanmean(calk[(cal.speed_raw > 0.3) & (cal.speed_raw < 1.0)] == 0)),
                             n_speed_0p3_1p0=int(((cal.speed_raw > 0.3) & (cal.speed_raw < 1.0)).sum()),
                             ang_over_6=float((cal.ang > 6).mean())), "rows": []}
    sub = {"all": c, "without ep 7": c[~((c.ds == "umiSample") & (c.ep == 7))], "raw>0.6m/s": c[c.speed_raw > 0.6], "raw>1.5m/s": c[c.speed_raw > 1.5],
           "slowed by >0.3 m/s": c[(c.speed_raw - c.speed_sm) > 0.3]}
    for b in ["1", "2-4", "5-19", "20+"]:
        sub["gap " + b] = c[c.bin == b]
    ins = lambda s, v: float(np.nanmean(s[f"k_{v}"] == 0)) if s[f"k_{v}"].notna().any() else np.nan
    for name, g in sub.items():
        if len(g) < 30:
            continue
        r = dict(subset=name, n=int(len(g)), arm_episodes=int(g.ae.nunique()))
        for v in ("raw", "sm", "lin"):
            k = g[f"k_{v}"]
            r[f"{v}_agree"] = ins(g, v); r[f"{v}_agree_ci"] = boot(g, lambda s: ins(s, v), 1000)
            r[f"{v}_pose_more"] = float(np.nanmean(k == -1)); r[f"{v}_pose_less"] = float(np.nanmean(k == 1)); r[f"{v}_unscored"] = float(k.isna().mean())
        r["sm_minus_lin"] = r["sm_agree"] - r["lin_agree"]; r["sm_minus_lin_ci"] = boot(g, lambda s: ins(s, "sm") - ins(s, "lin"), 1000)
        r["model_speed_rot_sm_inside"] = float((g.pos_sa_sm == 0).mean()); r["model_speed_only_sm_inside"] = float((g.pos_s_sm == 0).mean())
        r["sm_speed_median"] = float(g.speed_sm.median()); r["raw_speed_median"] = float(g.speed_raw.median())
        B["rows"].append(r)
    B["ang_over_6rad_s_share_bad"] = float((c.ang > 6).mean())
    B["ang_over_6rad_s_share_bad_repaired_frames"] = float((c[c.decision == "repaired"].ang > 6).mean())
    more = c[c.k_sm == -1]
    B["still_pose_more_after_repair"] = dict(n=int(len(more)), speed_sm_median=float(more.speed_sm.median()), flow_median=float(more.flow.median()),
                                             flow_median_when_agree=float(c[c.k_sm == 0].flow.median()), speed_sm_median_when_agree=float(c[c.k_sm == 0].speed_sm.median()))
    e7 = c[(c.ds == "umiSample") & (c.ep == 7)]
    if "k_fused" in c.columns and len(e7):
        B["episode7"] = {v: ins(e7, v) for v in ("raw", "sm", "lin", "fused")}; B["episode7"]["n"] = int(len(e7))
    out["B_camera"] = B
    TB = pd.DataFrame(B["rows"])
    print("\n=== B. camera agreement on real bad steps,", which, "| calibration on untouched steps:", {k: round(x, 3) if isinstance(x, float) else x for k, x in B["calibration"].items()})
    print(TB[["subset", "n", "arm_episodes", "raw_agree", "sm_agree", "sm_agree_ci", "lin_agree", "sm_minus_lin", "sm_minus_lin_ci", "raw_pose_more", "sm_pose_more", "sm_pose_less", "sm_unscored", "raw_unscored", "model_speed_only_sm_inside", "model_speed_rot_sm_inside", "sm_speed_median"]].round(3).to_string(index=False))
    print("angular speed > 6 rad/s: bad steps", round(B["ang_over_6rad_s_share_bad"], 3), "| arriving on a repaired frame", round(B["ang_over_6rad_s_share_bad_repaired_frames"], 3), "| untouched", round(B["calibration"]["ang_over_6"], 4))
    print("still pose-more after repair:", B["still_pose_more_after_repair"], "| episode 7:", B.get("episode7"))
json.dump(out, open(f"{R}/repair_tests_{which}.json", "w"), indent=1)
