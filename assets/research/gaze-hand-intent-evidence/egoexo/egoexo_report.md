# Gaze+hand intent on real Ego-Exo4D data — first numbers

2026-12-17. Same protocol family as the HoloAssist run
(`../holoassist/REPORT.md`) and the published simulation note.
Nothing public was updated; no raw data is redistributed here, only
aggregate numbers.

## Data reconnaissance (what the downloaded subset actually contains)

Subset on the 5090 (`~/egoexo-data`, verified): metadata +
annotations + take_eye_gaze. Findings that shaped the episode
definition:

- **No verb/noun contact segments.** The usable event annotations are
  keystep segments (850 takes, 20,710 segments, median segment
  6.4 s, 17 scenarios: cooking, Covid test, bike repair, CPR),
  atomic descriptions (timestamped text, 5,014 takes), and relations
  object masks (1,790 takes).
- **Eye gaze**: `general_eye_gaze.csv` is yaw/pitch + depth in the
  CPF (central pupil frame) at 10 Hz; `general_eye_gaze_2d.csv`
  gives the projection into the 1408×1408 ego RGB image
  (`frame_num`/10 = seconds into the take). 4,990/5,035 takes have it.
  The 2D projection is what we used — it shares the image plane with
  relations object boxes and hand 2D annotations, so no camera pose
  or trajectory is needed for image-plane geometry.
- **Hand GT is a 10-second window, not full takes.** ego_pose hand
  annotation covers 351 takes (286 train / 65 val), median span
  exactly 10.0 s at 10 Hz (frame step 3 at 30 fps), with 3D joints in
  a world frame and 2D projections per camera including ego
  `aria01` (wrist in-frame 94% in the pilot subset). Body pose is
  similar (1,082 takes). There is no full-take hand signal in this
  subset; that would need `ego_pose_pseudo_gt` (not downloaded).
- **Relations object geometry is real but sparse in ego view.**
  Object masks are 1 Hz RLE masks; the annotator click box
  (upperLeft/bottomRight) gives an ego-image bounding box for ~94%
  of mask frames. But ego-camera object count per take has median 1
  overall (cooking takes median ~8–11; Covid median 0 — mostly
  exo-annotated), and `object_names` is a one-frame object inventory,
  not hand tracking. A pilot "wrist enters object bbox" contact
  definition on hand∩relations takes yielded only **16 events in
  10 takes** — too few. This is why the primary episode is not
  object-contact (see below), unlike HoloAssist.
- **Intersections**: hand∩keystep∩relations = 264 takes;
  hand∩keystep transitions inside the hand window = 273.
- **Split**: official keystep train/val is already
  participant-disjoint (168 vs 51 participants, overlap 0), so we
  used it as-is. 18 keystep-train takes are absent from takes.json
  and were dropped.

## Episode definition

**Keystep transition**: event time = start of a keystep segment
whose step differs from the previous segment; target = its
`step_unique_id`; candidates = distinct steps occurring in the take,
excluding the previous step. This is "which step/object-involving
action comes next" rather than literal next-touch — the closest
well-populated analogue Ego-Exo4D supports without extra downloads.
Two tiers:

- **Tier A (full protocol, hand window)**: transitions inside the
  hand-GT window with ≥2.6 s of pre-window. Train 221 episodes /
  120 takes / 43 participants; test 49 / 29 / 15. Median 14
  candidates, mean chance **11.9%** (test). Test scenarios are
  Covid-heavy (22/49).
- **Tier B (scale, context+gaze)**: all keystep transitions.
  Train 14,680 / 624 takes / 168 participants; test 4,602 / 176 /
  51. Median 24 candidates, mean chance **5.8%**.

**Features** per candidate, window [−2.6 s, horizon], candidate-
scoring conditional logistic regression per horizon/ablation
(same family as HoloAssist):
- context: train transition log-prob P(cand|prev), scenario
  frequency, seen/count so far in take, recency, typical-position
  match.
- gaze / hand: *profile similarity* — current window summary
  (gaze mean position/dispersion/speed in ego image; wrist mean
  position/speed/in-frame fraction) vs the train-estimated mean
  summary before transitions into that candidate step. This is
  weaker than HoloAssist's candidate-object geometry (there is no
  per-step object position), and the numbers show it.
- ECE on test max-probability (10 bins); abstention = predict only
  above confidence threshold.

## Results (test accuracy)

Tier A — full protocol, n=49, chance 11.9%:

| horizon | context | gaze | hand | gaze+hand | fused | fused ECE |
|---|---|---|---|---|---|---|
| −2.0 s | .592 | .306 | .204 | .347 | **.612** | .126 |
| −1.5 s | .592 | .224 | .245 | .286 | **.612** | .115 |
| −1.0 s | .592 | .245 | .204 | .306 | .592 | .122 |
| −0.56 s | .592 | .306 | .204 | .286 | .571 | .224 |
| −0.3 s | .592 | .306 | .204 | .306 | .592 | .249 |
| 0 s | .592 | .286 | .204 | .286 | .551 | .231 |

Fused 95% bootstrap CI is ±14 pts at n=49 (e.g. −0.56 s:
.429–.714) — Tier A differences between ablations are not
resolvable; read it as "context ≈ fused ≫ gaze > hand > chance".
Abstention (fused, −0.56 s): threshold 0.3 → 90% coverage at 59%
accuracy; 0.5 → 67% at 70%; 0.7 → 43% at 67% (non-monotone at the
top, small n).

Tier B — scale, n=4,602, chance 5.8%:

| horizon | context | gaze | fused (ctx+gaze) | fused ECE |
|---|---|---|---|---|
| −2.0 s | .377 | .077 | .373 | .123 |
| −1.5 s | .377 | .076 | .372 | .124 |
| −1.0 s | .377 | .078 | .374 | .122 |
| −0.56 s | .377 | .078 | .374 | .122 |
| −0.3 s | .377 | .083 | .374 | .123 |
| 0 s | .377 | .082 | .373 | .124 |

Fused CI ±1.4 pts. Abstention (fused, −0.56 s) is clean and
monotone: 0.3 → 76% coverage at 44% accuracy; 0.5 → 45% at 56%;
0.7 → 22% at 67%. ECE ~0.12 throughout: the model is
overconfident, unlike HoloAssist's .02–.07.

## Comparison with HoloAssist

| | HoloAssist approach | Ego-Exo4D Tier A | Ego-Exo4D Tier B |
|---|---|---|---|
| target | next touched noun | next keystep | next keystep |
| test n / chance | 313 / 17.0% | 49 / 11.9% | 4,602 / 5.8% |
| context (−0.56 s) | .284 | .592 | .377 |
| gaze | .233 | .306 | .078 |
| hand | .233 | .204 | — |
| fused | .332 | .571 | .374 |
| fused ECE | .060 | .224 | .122 |

The story flips. In HoloAssist, fusion beat every single modality
at every horizon and context was the weakest leg. In Ego-Exo4D
keysteps, **task-script context dominates** (37.7% at scale vs
5.8% chance, 6.5×), gaze profile similarity is real but small
(7.8% vs 5.8% chance) and adds nothing on top of context
(fused .374 < context .377). Two reasons, in likely order:
(1) keystep sequences are far more scripted than HoloAssist noun
choices — the previous step plus position-in-task nearly determines
the next; (2) our gaze/hand features are profile similarities, not
candidate-object geometry, because Ego-Exo4D in this subset has no
per-candidate object position to point gaze/hand at. The horizon
trend is flat in both datasets, again suggesting annotator-defined
segment boundaries blur the pre-contact ramp.

What survives: gaze alone beats chance at every horizon in both
tiers (Tier A gaze 30.6% vs 11.9% chance at −0.56 s), and
abstention trades coverage for accuracy monotonically at scale.
What does not survive: "fusion > context" — that was a property of
the HoloAssist target definition, not a universal.

## Caveats

- Tier A test n=49: all Tier A ablation gaps are within noise.
  Its value is showing hand/gaze signals exist above chance in the
  full protocol, not ranking them.
- Profile-similarity features are a weak substitute for object
  geometry; a negative fusion result here does not mean gaze/hand
  would not help with real candidate positions.
- Keystep target ≠ touched object. Steps bundle object + action +
  script position; context strength is partly definitional.
- Hand window is a benchmark clip (10 s), possibly selected for
  hand visibility; Tier A takes/scenarios are not a random sample
  (Covid 45% of test episodes).
- Gaze 2D projection and wrist 2D are image-plane; head motion
  moves both, inflating profile similarity for steps done in
  similar postures.
- ECE ~0.12: probabilities need recalibration (e.g. temperature
  scaling on a held-out slice) before abstention thresholds mean
  what they say.

## Cooking object-contact tier (real object geometry)

Added 2026-12-17 evening, existing subset only, no new download.
This tier exists to answer the question Tier A/B could not: does
gaze help when features point at real candidate-object positions
instead of step profiles?

**Episode definition.** Cooking takes only. Event = an atomic
description whose manipulation verb's direct object uniquely matches
a relations ego object (head-noun match plus modifier/direct-object
rules: no other content word between verb and head noun, adjective
conflicts rejected, generic heads like "container" need modifier
alignment), with target different from the previous matched object
(object switch, analogous to HoloAssist noun-change). Multiple
annotators' events are merged and deduplicated. Candidates =
relations ego objects with a click box in the pre-window
[t−2.6 s, t] (visible candidates), excluding the previous object,
≥3 required; the target must also have a pre-window box. Official
relations train/val split, participant-disjoint (verified overlap
0). Train 90 episodes / 30 takes / 24 participants; test 37 / 16 /
12; median 3 candidates; mean chance **30.6%** (test). A pooled
5-fold participant-group CV (n=127, chance 29.4%) is reported as a
secondary estimate because the official test is small.

**Match audit.** A looser head-noun matching was audited on 30
random events and ~11/30 targets were wrong (location/instrument
nouns matched instead of the manipulated object); that variant was
discarded. With the direct-object rules above, a fresh 30-event
random audit was 30/30 plausible. Residual matching noise is still
possible; the audit is text-level, not video-verified.

**Features.** Gaze geometry to the real click box (image plane,
box center interpolated between 1 Hz box frames): dwell share
inside box, dwell within 0.1 of center, mean/min/recent
gaze-to-center distance, distance trend, plus box
presence/area/eccentricity in the full gaze set (`gaze_core`
excludes those three). Context as before (train name-transition,
scenario frequency, seen/count/recency). **Hand leg: 0 episodes**
in both splits fall inside the 10 s hand-GT window, so no hand
ablation is possible in this tier until `ego_pose_pseudo_gt`
arrives; hand features in the code are inert here.

Descriptive (−0.56 s, test): median gaze-to-center distance
0.135 (target) vs 0.253 (other visible candidates), in units of
image width; mean dwell-inside-box 22.0% vs 6.4%.

Results (official split, test n=37, chance 30.6%):

| horizon | context | gaze | gaze_core | fused | fused ECE |
|---|---|---|---|---|---|
| −2.0 s | .568 | .541 | .405 | **.730** | .219 |
| −1.5 s | .568 | .568 | .486 | **.703** | .153 |
| −1.0 s | .568 | .595 | .595 | **.838** | .231 |
| −0.56 s | .568 | .703 | .649 | **.784** | .071 |
| −0.3 s | .568 | .703 | .730 | **.865** | .111 |
| 0 s | .568 | .811 | .811 | **.838** | .105 |

Fused 95% bootstrap CI at −0.56 s is .649–.919 (n=37 — wide).
Abstention (fused, −0.56 s): threshold 0.5 → 97% coverage at 81%
accuracy; 0.7 → 57% coverage at 95%. Pooled CV (n=127) tells the
same story with less noise: at −0.56 s context .496 / gaze .606 /
gaze_core .591 / fused .717; at −2.0 s .496 / .496 / .378 / .606;
at 0 s .496 / .717 / .669 / .803.

**Sensitivity (not primary).** Keeping all take objects as
candidates (not just visible ones) gives test n=66, chance 22.9%,
gaze .742 and fused .788 at −0.56 s — but most non-target
candidates have no box in the window while the target is selected
to have one, so box availability itself leaks; that variant is
reported only to show the bias direction, in
`analysis/cooking_results_allcand.json`.

**Comparison.** Against HoloAssist (fused .332, gaze .233, chance
17.0% at −0.56 s) and Tier B (context .377, gaze .078, chance
5.8%): with real object geometry, gaze is by far the strongest
single leg (.703 official / .606 CV vs 30.6%/29.4% chance) and
fusion beats context, reversing the Tier B profile-similarity
result. Three caveats keep this from being a clean win: (1) only
median 3 visible candidates, so absolute accuracy is not
comparable across tiers; (2) atomic-description timestamps mark
an action already underway to an unknown degree, so the horizon
ramp (.54 → .81 gaze) partly reflects gaze arriving with the
action rather than preceding contact — unlike HoloAssist
approach-end timing; (3) visible-candidate selection and scenario
skew (test is 19/37 Cooking Noodles) limit generality. The
defensible claim is narrower: gaze-to-object geometry carries
large signal where step-profile similarity carried almost none,
and context+gaze fusion helps in the object tier while it did not
in the keystep tier.

## Pseudo-GT hand at scale (full keystep protocol)

Bo approved the `hand_pose`-filtered `ego_pose_pseudo_gt` download
(421 files, 52.8 GB; the unfiltered keystep slice dry-ran at
80.1 GB, not the ≈23 GB estimated above). Download completed
421/421, 0 failed; `lab22 verify` over all downloaded files:
22,102/22,102 ok.

**What the pseudo-GT actually covers.** Files land in
`annotations/ego_pose/{train,val}/hand/automatic/<take_uid>.json`,
same schema as manual GT: per-frame (30 fps, frame step 1,
full-take span) entries with `annotation3D` (21 joints/hand,
world frame, `num_views_for_3d`) and `annotation2D` per camera
including ego `aria01`. No confidence field. Coverage is the
catch: only **421 takes** have automatic hand files (322 train /
99 val), i.e. 322/668 keystep-train and 99/182 keystep-val takes
— the benchmark's hand subset, not all keystep takes. Aria01
wrist is present in ~99% of sampled frames. Against manual GT on
the 170 intersection takes (86 with ≥10 common timestamps,
11,417 points): wrist-centroid distance median 0.005 of image
width (~7 px), p90 0.043; per-coordinate trajectory correlation
median 0.84. Pseudo labels are noisy but track the manual wrist
well at profile-feature granularity.

**Tier P episodes**: same keystep-transition definition as
Tier B, restricted to pseudo-covered takes. Train 5,503 episodes
/ 301 takes / 83 participants; test 2,063 / 94 / 30. Median 19
candidates, mean chance **6.0%** (test). Same features/model as
Tier A/B; context and gaze profiles from full keystep train,
hand profiles from pseudo-covered train; hand summary from
automatic aria01 wrists (in-frame fraction rescaled for 30 fps).

Tier P — full protocol at scale, n=2,063, chance 6.0%:

| horizon | context | gaze | hand | gaze+hand | fused | fused ECE |
|---|---|---|---|---|---|---|
| −2.0 s | .398 | .081 | .084 | .095 | .399 | .128 |
| −1.5 s | .398 | .081 | .083 | .097 | .398 | .130 |
| −1.0 s | .398 | .085 | .089 | .094 | .400 | .127 |
| −0.56 s | .398 | .089 | .089 | .102 | **.405** | .123 |
| −0.3 s | .398 | .096 | .090 | .099 | .403 | .124 |
| 0 s | .398 | .091 | .092 | .099 | .402 | .126 |

Fused 95% bootstrap CI at −0.56 s: .384–.427. Paired bootstrap
fused−context: +0.7 pts at −0.56 s, CI [−0.2, +1.6] — includes
zero at every horizon (range −0.0 to +0.7 pts). Gaze+hand−gaze
is positive and significant at −2.0/−1.5/−0.56 s (+1.3–1.6 pts),
so the hand leg carries real signal on top of gaze; it just does
not move the needle on top of script context. Abstention
(fused, −0.56 s) monotone: 0.3 → 83% coverage at 45% accuracy;
0.5 → 49% at 56%; 0.7 → 25% at 66%. ECE ~0.12, same
overconfidence as Tier B; single-modality ECEs are small
(gaze .015, hand .013 at −0.56 s).

**Answer to the Tier A/B open question.** At scale, hand ≈ gaze
as a single leg (.089 vs .089 at −0.56 s, both ~1.5× chance),
gaze+hand beats either alone (.102), but fused adds at most
+0.7 pts over context with a CI covering zero. The Tier B
conclusion stands with the hand leg included: in the keystep
target definition, task-script context dominates and
profile-similarity gaze/hand features do not materially improve
on it. Contrast the cooking object tier above, where gaze to
real object geometry is the strongest leg — the difference is
the feature/target geometry, not the modality. Caveats: pseudo
coverage selects the hand-benchmark subset (test is 32% Covid,
18% omelet); profile features remain a weak substitute for
candidate geometry; pseudo-label noise (p90 centroid error 4.3%
of image width) attenuates the hand leg by an unknown amount.

## Next steps (need Bo's approval for any download)

1. ~~`ego_pose_pseudo_gt` filtered to keystep takes~~ — done
   2026-12-17 (section above; actual filtered size 52.8 GB,
   coverage 421 takes). Full four-way keystep protocol now runs
   at test n=2,063.
2. ~~Cooking-only object-contact tier~~ — done 2026-12-17 (section
   above). Note the "~8–11 ego objects" figure was the object
   inventory; objects with ≥5 ego click-box frames are median 2
   per cooking take, which is why the visible-candidate tier is
   small. Hand leg still needs (1).
3. **Trajectory/point cloud**: take_trajectory ≈101 MB/take
   (≈86 GB for keystep takes), take_point_cloud ≈1.22 GB/take
   (≈1 TB for keystep takes — not viable whole; per-take filter
   for a cooking subset only). Only worth it if we move to 3D
   gaze-ray/object geometry; image-plane features do not need it.
4. Temperature scaling + per-scenario breakdown before any of
   these numbers go near the public note.

## Files

`analysis/recon.py`, `recon2.py`, `recon3.py`, `pilot_contact.py`,
`pilot_keystep.py` (+ logs), `analysis/run_egoexo.py`,
`analysis/results.json`, `analysis/run.log`. Cooking tier:
`analysis/cooking_recon*.py`, `analysis/cooking_run.py`,
`analysis/cooking_results.json` (+ `_allcand` sensitivity),
`analysis/cooking_run.log`. Pseudo-GT tier:
`analysis/pseudo_recon.py`, `analysis/pseudo_extract.py`,
`analysis/pseudo_run.py`, `analysis/pseudo_results.json`
(+ `pseudo_*.log`). Computation ran on the 5090
(miniforge numpy); data stayed there.
