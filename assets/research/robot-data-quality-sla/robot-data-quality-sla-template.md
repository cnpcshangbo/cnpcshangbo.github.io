# Robot Data Quality SLA -- Template v0.1

A quality service-level agreement for robot training data, built on three
gates: check the rig before recording, fail safe while recording, and accept
or reject each episode before it reaches training.

This template is not legal advice. Have counsel review it before signing.
Every [X] is a placeholder. Detector thresholds in Sections 3-5 don't
transfer between rigs: set each one by fault injection on the actual rig
where a fault can be injected (known teleports, freezes, clock offsets,
occlusions; measure detection and false-alarm rates; then write the number
down). Commercial and sampling values -- credits, deadlines, sample sizes,
yield targets -- are negotiated, not calibrated. Values marked "example"
come from the author's public audits and are starting points for that
calibration, not universal standards.

---

## 1. Parties and scope

- Buyer: [legal name], the party that trains models on the data.
- Vendor: [legal name], the party that collects, labels, or delivers
  the data. An internal collection team can sign the Vendor side; the
  remedies in Section 12 then read as escalation steps instead of credits.
- Data in scope: [teleoperation / egocentric human video / handheld or
  wearable capture / field collection / simulation], for tasks [list],
  embodiments [list], environments [list].
- Delivery unit: one episode -- a single continuous recording of one
  task attempt, with every sensor stream and label on the list in the Quality
  Specification, plus the manifest fields in Section 8. Partial episodes are not deliverable unless marked as such.
- Specification version: this SLA refers to Quality Specification
  v[X.Y] (Section 13). Data collected under an older version is judged by
  that version, and each manifest entry records its version.

## 2. Definitions

- Usable hour: 3,600 seconds of episode time that passed Gate 3
  acceptance. Rejected and quarantined time doesn't count. If only part
  of an episode is masked (Section 7), the unmasked remainder counts.
- Defect: any condition in the Gate 1–3 tables that fails its check.
- Severity S1 (blocking): the episode can't be used for training as
  delivered (missing stream, unrecoverable timestamps, wrong calibration,
  wrong units or ranges, missing required manifest fields, label covering
  the wrong task).
- Severity S2 (maskable): a bounded stretch is bad and can be masked
  without losing the episode (a teleport cluster, a freeze, an occlusion,
  a bounded timestamp fault).
- Severity S3 (cosmetic): faults outside the required fields that don't
  change training signal (naming style, redundant fields). Fixed on
  re-export; never a reason to reject by itself.
- Recorded hour: 3,600 seconds of session recording time from the Gate 1/2
  session logs, including aborted and re-recorded attempts, before any
  disposition. Vendor does not improve yield by discarding attempts
  off-manifest. Session: one continuous collection run on one rig under one
  Gate 1 log. Reporting period: [calendar month / other], the window the
  Section 6 metrics and Section 12 remedies apply to. Rework: any fix
  applied after first delivery (relabel, re-export, re-collect). Fees: the
  amounts payable for the reporting period under the main agreement.
- First-pass acceptance: share of delivered episodes accepted at Gate 3
  without rework. Accept-with-masks counts as accepted; the masked share
  is reported separately in Section 6, so masking can't hide inside this
  number.
- Cost of poor quality: (cost of rejected hours + rework cost +
  re-collection cost) / usable hours, in [currency] per usable hour,
  computed per reporting period.

## 3. Gate 1 -- Pre-flight (before recording)

No episode starts until the rig passes Gate 1. This is the arming-check
step: a rig that fails does not record, the same way a flight controller
refuses to arm. Results are logged per session and attached to every
episode from that session.

| Check | How it is measured | Threshold | On failure |
|---|---|---|---|
| Calibration identity | Calibration file hash matches the rig's registered version | exact match | Do not record |
| Calibration validity | Reprojection / hand-eye residual on a known target | residual ≤ [X] px (or [X] mm) | Recalibrate, re-check |
| Clock sync | Offset between every pair of sensor clocks, measured on a sync event, not assumed from timestamps | \|offset\| ≤ [X] ms | Do not record |
| Sustained frame rate | Record a [X]-minute soak at production settings; report per-stream fps over time, not just the mean | no stream drops below [X]% of nominal for more than [X] s | Fix thermals/settings, re-soak |
| Sensor health | Every stream present, non-empty, values in physical range | all streams pass | Do not record |
| Observability | The task workspace and both end-effectors are visible in the required views at start pose | [X] of [X] views clear | Reposition, re-check |
| Storage and identity | Free space ≥ [X]× session plan; operator, rig, task IDs entered | both true | Do not record |

Example, from the author's own capture audit (unpublished measurements,
December 2026): one egocentric capture device held a clean 30 fps and
then stepped down to 15 fps at 56 s, consistent with thermal throttling.
A mean-fps check on a one-minute clip can pass that rig. A longer soak
that reports fps over time shows the step, which is why the frame-rate
row asks for fps over time.

## 4. Gate 2 -- In-recording failsafe (while recording)

Gate 2 runs during collection. Its job is not to log problems for later;
it is to tell the operator now, while re-recording is still cheap. Every
Gate 2 alarm carries a degraded-mode action, not just a record.

| Check | How it is measured | Threshold | On failure |
|---|---|---|---|
| Pose teleport | Per-step pose/joint displacement vs. a motion model (for example constant-velocity with Huber loss) | step speed > [X] m/s, joint speed > [X] rad/s, joint acceleration > [X] rad/s², or motion-model innovation > [X] | Alarm operator; mark stretch S2; prompt re-record if stretch > [X] s |
| Freeze | Any pose, joint, or sensor stream bit-identical while the task or another stream shows motion (channels expected to hold still, such as a closed gripper, are exempt) | ≥ [X] s mid-task | Alarm; mark S2; check tracker before next episode |
| Tracking loss / occlusion | Tracker confidence or visibility flag per end-effector | lost > [X] s | Alarm; mark S2 |
| Cross-stream disagreement | Two independent witnesses (for example recorded pose vs. camera check) disagree | disagreement rate > [X]% of frames in a rolling [X] s window | Alarm operator; mark episode for Gate 3 review |
| Timestamp integrity | Monotonicity and inter-frame dt per stream | any non-monotonic step; dt > [X]× median counts as a dropout | Mark S2; more than [X] dropouts per [X] minutes stops the session |
| Sync drift | Clock offset re-measured at session end vs. Gate 1 value | drift > [X] ms | Quarantine session episodes pending review |

Example screening lines from the author's public audit of teleoperation
data: joint speed above 3 rad/s and joint acceleration above 50 rad/s²
were treated as review triggers, not automatic rejects, because a fast
commanded motion can be real. In a separate corpus run over 22 public
datasets (76 episodes, 425,288 arm-frames), a speed check flagged 706
arm-frames as teleports (steps above 3.0 m/s on those rigs), 0.166% of
arm-frames, with 77% of the flags concentrated in five episodes. That is
a flag rate for that corpus, not a benchmark defect rate. In that corpus,
flags clustered, which is why Gate 2 alarms during the session instead of
averaging out at delivery.

Gate 2 implementation note: the architecture (what is checked, when, and
what the operator is told) is intended to transfer between rigs. The
detectors partly transfer. The thresholds do not. Honest status: Gate 2
has so far been tested by replay on recorded data, not live on a rig, and
this template is v0.1. Treat the first deployment as the validation run
and write what it measures back into the Specification. Each threshold above is set by fault
injection on the Vendor's rig and recorded in the Quality Specification
with its measured detection and false-alarm rates.

## 5. Gate 3 -- Episode acceptance (before training)

Every delivered episode gets exactly one disposition: accept,
accept with masks, quarantine (held for human review), or
reject. Nothing enters a training set without a disposition, and no
episode is silently deleted: rejected episodes stay in the manifest with
their reason codes. [Buyer / Vendor] runs Gate 3 and issues dispositions
within [X] business days of delivery. Quarantined episodes are resolved
within [X] business days; unresolved ones default to [accepted /
rejected]. Disposition disputes go to [named process], and the disputed
episodes stay quarantined until it decides.

| Check | How it is measured | Threshold | On failure |
|---|---|---|---|
| Completeness | Every stream and label on the Specification list present, manifest fields included | 100% present | Reject (S1) |
| Schema conformance | Units, ranges, and dtypes match the Specification per channel | exact match | Reject (S1) until re-exported; naming-style faults alone are S3 |
| Timestamp audit | Monotonic, dropout rate, cross-stream alignment on delivered files | dropout ≤ [X]%; alignment ≤ [X] ms | Bounded fault: mask (S2). Unrecoverable: reject (S1) |
| Physics checks | Gate 2 checks re-run offline on delivered data | S1 defects = 0; S2 masked stretch ≤ [X]% of episode | Mask within limit; masked stretch over limit, or any S1: reject |
| Label coverage | Label segments cover the episode; gaps/overlaps counted | coverage ≥ [X]%; overlaps = 0 | Quarantine for relabel (S1 until fixed) |
| Task outcome | Success/failure label present and consistent with the episode | present on 100% | Quarantine (S1 until fixed) |
| Provenance | Section 8 fields complete and internally consistent | 100% complete | Reject (S1) |

Example, from the author's audit of five robot-data companies: one
teleoperation dataset mixed two units and at least four distinct ranges
in the same gripper channel across episodes. The 20 public sample
episodes passed the timestamp and motion checks that could be run on
them; the schema row above is what catches the unit mixing, and it is an
S1 because action normalization silently breaks on mixed units.

## 6. Quality metrics (reported per period, per source)

Both parties compute these from the same manifest. A metric without its
denominator isn't a metric; every rate below is reported with its n.

- Usable-hour yield = usable hours / recorded hours. Target ≥ [X]%.
- First-pass acceptance = episodes accepted without rework / episodes
  delivered. Target ≥ [X]%.
- Defect rate by type = defects of each type / episodes (and per
  1,000 frames where frame-level). Reported by severity.
- Rework rate = episodes requiring rework / episodes delivered.
  Rejection rate = rejected episodes / episodes delivered. Targets:
  rework ≤ [X]%, rejection ≤ [X]%.
- Masked share = masked seconds / accepted episode seconds.
  Target ≤ [X]%.
- Cost of poor quality as defined in Section 2. Target ≤ [X] [currency]
  per usable hour.
- Gate 1 pass rate = sessions passing pre-flight first try / sessions.
- Gate 2 alarm rate = alarms / recorded hour, by type. A rate of zero
  over at least [X] recorded hours is treated as a detector fault until a
  seeded-fault test passes.

Measurement honesty clause: a flag-precision number (share of flagged
frames an independent check disagrees with the recorded pose on) is not a
defect rate, and neither party reports it as one. Example: in the
author's camera check on 18 public datasets, the cameras disagreed with
the recorded pose on an estimated 89% (95% CI 74-98) of speed-check flags
and 87% (79-93) of corrected-innovation flags arriving at 0.6-1.5 m/s.
Those are set-level estimates of pose-video disagreement, not
flag-by-flag confirmation of defects, and they say nothing about how
common defects are in the full corpus. An SLA report keeps that
distinction.

## 7. Masking and repair

- Masking is preferred over deleting: mask the bad stretch, keep the rest
  of the episode, and record the mask in the manifest.
- Masked values must be marked as not-a-measurement in the delivered
  format. Interpolated or repaired values, if delivered at all, are
  delivered in separate fields, never overwriting the raw stream.
- Raw data is never overwritten. Every repair produces a new version with
  a pointer to its parent.

## 8. Provenance and traceability

Every episode manifest entry carries: episode ID; task; embodiment; rig ID
and sensor configuration; calibration version and hash; operator or vendor
ID; collection site and date; Gate 1 session log reference; Gate 2 alarm
summary; labeler IDs and label tool/version; schema/Specification version;
disposition and reason codes; mask list; episode version and parent
pointer if repaired; model-generated label flag with model name and
version if applicable; partial-episode flag if applicable. Any episode must be traceable to
its source within [X] business days of a Buyer query. Source frame indices
and raw timestamps are retained through every format conversion, so
duplication or resampling introduced downstream stays reversible.
(Example, author's own audit, December 2026: in one format conversion,
31.8% of rows were duplicates, and retained source indices made the
duplication fully reversible.)

## 9. Incoming inspection and sampling

- Pilot audit: before volume delivery, Vendor delivers a pilot batch
  of [X] episodes per task/rig combination. Buyer runs the full Gate 3
  suite plus human review of a random [X]% sample. Volume delivery starts
  only after pilot first-pass acceptance ≥ [X]%.
- Ongoing sampling: Buyer can human-review a random sample of each
  delivery. Sample size follows the agreed plan: [X]% of episodes or
  [X] episodes, whichever is larger, stratified by task and by rig, with operator as a third stratum.
- Acceptance sampling rule: if more than [X]% of sampled episodes contain
  an S1 defect, the whole delivery is quarantined and inspected at
  Vendor's cost. Buyer completes incoming inspection within [X] business
  days of delivery.
- Audit right: Buyer can re-run all Gate 2 and Gate 3 checks on delivered
  and raw data, inspect Gate 1 session logs, and witness or repeat Gate 1
  on the physical rig. Gate 1 cannot be re-run from recorded data alone:
  no check on recorded data finds a constant calibration error. Buyer can
  also audit the collection process (rig, calibration records, operator
  training records) on [X] days' notice, [X] times per [period]. Vendor
  retains raw data and Gate 1 logs for [X] months after delivery.

## 10. Label quality

- Calibration set: a fixed set of [X] gold episodes, labeled by
  [agreed process], used to qualify labelers and to re-check drift every
  [period]. A labeler below [X]% agreement with gold does not label
  production data.
- Inter-annotator agreement: [X]% of episodes are double-labeled;
  agreement (for example Cohen's kappa on segment labels, boundary offset in
  seconds) is reported per period. Target kappa ≥ [X]; median boundary
  offset ≤ [X] s.
- Label schema: one versioned taxonomy; free-text labels follow the
  written guideline v[X.Y]. Model-generated labels are marked as such in
  the manifest, with the generating model and version. (Example, author's
  audit: all labels in one company's public sample were model-generated.
  The manifest said so and the listing page did not. The manifest is the
  contract surface, so the marking belongs there.)
- Outcome labels: success/failure uses the written rubric in the
  Specification, including how partial success and recovered failures
  count. The counting unit (step vs. episode) is stated wherever a rate
  is reported.

## 11. Reporting cadence

- Dashboard: Vendor maintains a quality dashboard with the Section 6
  metrics per source, updated at least every [X] days.
- Quality review: both parties review the dashboard every [X] days,
  covering top defect types and corrective actions. Actions get owners
  and dates.
- Incident report: the party that finds an S1 defect after acceptance
  notifies the other within [X] business days. Vendor delivers a root
  cause (operator technique, rig or sensor fault, software, vendor
  process, labeling guideline) and corrective/preventive action report
  within [X] business days. The fix is verified on the next delivery,
  not assumed.

## 12. Remedies (ladder)

Applied per reporting period, in order, except step 5 for falsified
records, which applies immediately. A period is a missed period when
usable-hour yield or first-pass acceptance falls below target by more
than [X] points. Only usable hours are billable; that payment term
belongs in the main agreement and is restated here so the ladder reads
standalone. Percentages are placeholders for negotiation.

1. Rework: Vendor re-labels, re-exports, or re-collects defective
   episodes at Vendor's cost within [X] days.
2. Replacement: rejected hours are replaced with accepted hours at no
   charge; only usable hours are billable.
3. Credit: a miss by more than [X1] points earns a credit of [Y1]% of the
   period's fees; a miss by more than [X2] points (X2 > X1) earns [Y2]%.
4. Corrective action plan: [N1] consecutive missed periods trigger a
   written plan with milestones, reviewed at every quality review.
5. Exit: [N2] consecutive missed periods (N2 > N1), or any falsified
   provenance, calibration, or quality record, allows Buyer to terminate
   for cause. Falsified records are not curable by rework.
6. Late-found defects: S1 defects found within [X] days of acceptance are
   treated as rejected episodes for that period's metrics and remedies,
   and trigger the Section 11 incident report.

## 13. Specification change control

- The Quality Specification (stream and label list, checks, thresholds,
  schema, label taxonomy) is versioned. Changes require written agreement and a version bump;
  threshold changes include the fault-injection evidence behind them.
- Data collected under version v[X.Y] is judged under v[X.Y], even if a
  newer version exists at delivery.
- Either party can propose tightening a threshold when defect data shows
  the current line is costing model performance; the proposal includes
  the measured link between that defect type and training outcomes, not
  just the defect count.

## 14. Data rights and privacy (placeholders)

- Ownership/license of delivered data and labels: [terms].
- Human-subject data: consent records retained by [party]; faces/voices
  handled per [policy]; Buyer receives [raw / de-identified] data.
- Vendor reuse of delivered data for its own models: [allowed / not
  allowed], on terms: [terms].
- Retention and deletion on termination: [terms].

## 15. Signatures

Buyer: ______________________  Name/title: ______________________

Vendor: ______________________  Name/title: ______________________

Effective date: __________  Term: [X] months, renewal [terms]

Specification version at signing: v[X.Y]  ·  First reporting period: [dates]

Governing law: [jurisdiction]. Liability cap: [terms]. Confidentiality:
[terms]. If this SLA and the main agreement conflict, [which] controls.

---

*Template v0.1, 2026-12-24, by Bo Shang. Example values are from the
author's audits linked in the accompanying note, except the two marked as
the author's own December 2026 measurements. Detector thresholds must be
calibrated per rig by fault injection before this template is used as a
contract. Not legal advice.*
