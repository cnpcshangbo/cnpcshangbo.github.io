# HoloAssist subset manifest

Source: official HoloAssist release, https://holoassist.github.io/
(Microsoft Research, ICCV 2023; Wang et al.). Licence:
CDLA-Permissive-2.0 (https://cdla.dev/permissive-2-0/). No licence
application or account needed; direct Azure blob downloads from
`https://hl2data.z5.web.core.windows.net/holoassist-data-release/`.

| File | Official size | What we fetched |
|---|---|---|
| `data-annotation-trainval-v1_1.json` | 117 MB | whole file |
| `eyes.tar` (gaze, all 2,221 sessions) | 2.63 GB | whole file, extracted to `data/eyes/` |
| `hands.tar` (3D hand pose) | 235 GB | **not** whole: header-index walk of first 700 sessions via HTTP Range (`walk_hands_index.py`, `data/hands_index.json`), then range-fetched episode/contact slices only (`fetch_hands.py`), ~1.5 GB (approach) + ~2.5 GB (nounchange) transferred, cached as palm trajectories in `data/hands_cache/` (280 npz) |
| head/imu/cam_info/video/depth tars | 5 GB–602 GB | not fetched; not needed for this protocol |

Local footprint: `data/` ≈ 5.1 GB. Reproduce: `python3 download.py 700`
then `python3 run_real.py` (hand slices fetch on demand, cached).

Selection: sessions in hands.tar order (July→autumn 2022 recordings)
with ≥2 usable episodes, capped at 140 sessions per episode definition;
110 sessions / 52 participant-proxy groups yielded usable approach
episodes after gaze/centroid availability filtering.
