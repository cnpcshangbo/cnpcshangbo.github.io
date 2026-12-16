# Gaze+hand intent on real HoloAssist data — first numbers

2026-12-16. Same protocol as the published simulation note
(https://cnpcshangbo.github.io/posts/2026/12/gaze-hand-intent-evidence/),
run on real egocentric data. Nothing public was updated.

## Setup

- **Data**: HoloAssist (Microsoft, ICCV 2023, CDLA-Permissive-2.0).
  Gaze rays + 3D hand pose (palm trajectory) + fine-grained verb/noun
  action segments. Subset details in `MANIFEST.md`.
- **Episode (primary, "approach")**: a fine-grained `approach` segment;
  contact = segment end; target = its noun. Candidates = nouns with ≥3
  fine actions in the session (median 5, mean chance 17.0%).
  **963 usable episodes, 110 sessions, 52 participant-proxy groups**
  (group = R-number prefix); train 650 / test 313, group-disjoint split.
- **Episode (secondary, "nounchange")**: first approach/grab/touch on a
  noun different from the previous segment's; contact = segment start
  (approach: end). 528 episodes, 86 sessions, test 113, chance 21.6%.
- **Object positions are not in HoloAssist.** Proxy: leave-one-out set of
  palm positions at that noun's other contact events (grab starts,
  approach ends) in the same session; features use nearest contact point.
  This assumes a roughly static layout and is the main caveat (below).
- **Features** per candidate: gaze dwell share (nearest candidate within
  20°, window −2.6 s→horizon), mean/recent gaze cos-angle; hand distance
  to nearest contact point, closing velocity, heading alignment; context
  = train-estimated noun-transition log-prob, past noun frequency,
  is-previous-noun. Candidate-scoring logistic regression (softmax),
  per horizon, per ablation. ECE on test max-probability; abstention =
  predict only above confidence threshold.

## Results (test accuracy)

Primary (approach, n=313, chance 17.0%):

| horizon | context | gaze | hand | gaze+hand | fused | fused ECE |
|---|---|---|---|---|---|---|
| −2.0 s | .284 | .252 | .243 | .246 | **.332** | .023 |
| −1.5 s | .284 | .240 | .188 | .230 | **.329** | .044 |
| −1.0 s | .284 | .233 | .227 | .240 | **.323** | .036 |
| −0.56 s | .284 | .233 | .233 | .240 | **.332** | .060 |
| −0.3 s | .284 | .246 | .313 | .262 | **.348** | .073 |
| 0 s | .284 | .262 | .275 | .265 | **.345** | .061 |

Fused 95% bootstrap CI ≈ ±5 pts (e.g. −0.56 s: .284–.380).
Abstention (fused, −0.56 s): threshold 0.3 → 63% coverage at 41%
accuracy; 0.5 → 16% coverage at 59%; 0.7 → 2% coverage at 86%.
At −0.3 s: 0.5 → 18% coverage at 65%.

Secondary (nounchange, n=113, chance 21.6%): context .460 at all
horizons; gaze .283→.336; hand .212→.354 (heuristic nearest-distance);
fused **.522 at −2.0…−0.56 s, .531 at −0.3 s**. Abstention at −0.56 s:
0.5 → 45% coverage at 71%; 0.7 → 19% coverage at 82%. ECE .05–.10.

## Real vs simulation

Simulation (6 candidates, chance 16.7%): fused .62 at −2 s rising to
.86 at −0.56 s and .96 at −0.3 s; gaze beats hand early, hand dominates
late. Real HoloAssist is far harder and flatter: fused ~.33 (approach)
with almost no horizon trend, gaze alone .23–.26, hand only separates
inside ~0.3 s. Three reasons, in likely order: (1) candidates are often
parts of one machine/furniture piece (nightstand assembly is the largest
task), so contact points cluster within ~10 cm and gaze rays cannot
separate them — median palm-to-target distance 6–7 cm vs 11–12 cm for
other candidates; (2) no true object positions — the contact-point proxy
smears each noun over everywhere it was ever touched, including while
held/moved; (3) "approach" segments in HoloAssist frequently start with
the hand already near/in contact with the object or the object already
held, so the clean pre-contact evidence ramp the simulation assumes
mostly is not there. The nounchange definition, closer to "next object
switch", recovers a stronger context signal (.46) and fused .52 —
task-script structure is real, but weaker than the simulation's .62.

What survives from the simulation story: fusion beats every single
modality at every horizon in both definitions; gaze dwell on target
rises toward contact (median dwell share 0 at −2 s → .18 at contact,
vs 0 for other candidates); abstention trades coverage for accuracy
monotonically and calibration is decent (ECE .02–.07 primary). What
does not survive: absolute accuracy levels and the steep late hand ramp.

## Caveats

- Object-position proxy (above) is transductive within session
  (leave-one-out over the session's other contacts, including future
  ones). A past-only variant was computed in the pipeline
  (`cent_past`) but not yet run as a full sensitivity; expect lower
  numbers, especially early in sessions.
- Participant identity is not released; split groups by R-number prefix,
  which may merge/split true participants.
- Sessions are the first 700 in tar order (mid/late 2022), capped at
  140 with ≥2 episodes — a convenience subset, task mix skewed to
  furniture assembly. Full-data run is a download-time decision, not a
  code change (index walk + slice fetch scale linearly).
- Approach-segment timing is annotator-defined; contact = segment end
  is approximate (±0.5 s plausible), which blurs horizon effects.
- Hand feature uses palm (joint 0) only; fingertip joints may sharpen
  late-horizon hand signal.

## Files

`download.py`, `walk_hands_index.py`, `fetch_hands.py`, `run_real.py`,
`results.json`, `run.log`, `MANIFEST.md`, `data/` (annotations, eyes,
hands index + slice cache).
