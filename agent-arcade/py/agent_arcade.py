"""Agent Arcade three-lane game — Python port of the browser version.

Source of truth: the inline <script> of
https://courses.hopeembark.org/ai-toolbox/workshop-2026-08-20/agent-arcade.html
(fetched 2026-11-26, 307 lines, single inline script block; a copy of the
extracted logic lives in reference/game-logic.js).

Rules (from the manuscript at game-agent-manuscript.html, verified against
the JS): three lanes, player ship, coins (+10) and hazards (-12, score
floored at 0), +0.02 survival per step, 450 steps or 3 lives lost ends a
run. A pseudorandom level seed determines the object sequence. Each
decision is recorded as four normalized sensor values (obs_dx,
obs_distance, coin_dx, coin_distance) plus an action label (LEFT/STAY/
RIGHT) and the immediate reward. The expert is a deterministic rule
policy; the learned policy is a class-balanced, distance-weighted k-NN
(k=9) over those four features.

This module is a line-for-line port: same RNG (mulberry32), same call
order, same float arithmetic, so the same seed produces the same object
sequence, expert actions and scores as the browser version. See
reproduce.py for the verification against the Node ground truth.
"""

from __future__ import annotations

import math

# ---------------------------------------------------------------------------
# RNG: mulberry32, exactly as in the JS (rngFor). All arithmetic is kept in
# unsigned 32-bit ints; JS bitwise ops are 32-bit, so the bit patterns match.
# ---------------------------------------------------------------------------

_MASK = 0xFFFFFFFF


def _imul(a: int, b: int) -> int:
    """Math.imul: low 32 bits of the product (signedness is irrelevant for
    the bitwise ops that follow, so unsigned is fine)."""
    return ((a & _MASK) * (b & _MASK)) & _MASK


class Rng:
    """mulberry32. rngFor(seed) in the JS."""

    def __init__(self, seed: int):
        self.a = seed & _MASK

    def __call__(self) -> float:
        a = (self.a + 0x6D2B79F5) & _MASK
        self.a = a
        # t = Math.imul(a ^ (a >>> 15), 1 | a)
        t = _imul(a ^ (a >> 15), a | 1)
        # t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
        t = ((t + _imul(t ^ (t >> 7), t | 61)) & _MASK) ^ t
        t &= _MASK
        # ((t ^ (t >>> 14)) >>> 0) / 4294967296
        return ((t ^ (t >> 14)) & _MASK) / 4294967296.0


def rng_for(seed: int) -> Rng:
    return Rng(seed)


# ---------------------------------------------------------------------------
# World
# ---------------------------------------------------------------------------

LEFT, STAY, RIGHT = -1, 0, 1
ACTIONS = (LEFT, STAY, RIGHT)


def action_name(a: int) -> str:
    return "LEFT" if a < 0 else ("RIGHT" if a > 0 else "STAY")


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _sign(v: float) -> int:
    return (v > 0) - (v < 0)


class World:
    """makeWorld(seed) in the JS. Plain attribute bag, same field names."""

    def __init__(self, seed: int):
        self.seed = seed
        self.rand = Rng(seed)
        self.step = 0
        self.lane = 1
        self.score = 0.0
        self.lives = 3
        self.entities = []  # list of dicts: {lane, type, y, hit}
        self.done = False
        self.last_reward = 0.0
        self.coins = 0
        self.hits = 0
        self.prev_dodge_lane = None  # expert_v2_mem only: lane dodged out of last step


def make_world(seed: int) -> World:
    return World(seed)


def spawn(w: World) -> None:
    rand = w.rand
    lane = math.floor(rand() * 3)
    typ = "coin" if rand() < 0.58 else "hazard"
    w.entities.append({"lane": lane, "type": typ, "y": -0.05, "hit": False})
    if typ == "hazard" and rand() < 0.18:
        safe = (lane + 1 + math.floor(rand() * 2)) % 3
        w.entities.append({"lane": safe, "type": "coin", "y": -0.13, "hit": False})


def state_of(w: World) -> dict:
    """stateOf(w). 'player' (lane/2) is computed by the JS but is NOT part
    of the 4-feature vector; kept here for completeness."""
    ahead = [e for e in w.entities if not e["hit"] and e["y"] < 0.91]

    def nearest(typ: str):
        cands = sorted((e for e in ahead if e["type"] == typ),
                       key=lambda e: -e["y"])
        return cands[0] if cands else None

    obs = nearest("hazard")
    coin = nearest("coin")
    return {
        "obs_dx": (obs["lane"] - w.lane) / 2 if obs else 0,
        "obs_d": _clamp((0.88 - obs["y"]) / 0.93, 0, 1) if obs else 1,
        "coin_dx": (coin["lane"] - w.lane) / 2 if coin else 0,
        "coin_d": _clamp((0.88 - coin["y"]) / 0.93, 0, 1) if coin else 1,
        "player": w.lane / 2,
    }


def vector(s: dict) -> list:
    """vector(s): the 4 model inputs, in CSV order."""
    return [s["obs_dx"], s["obs_d"], s["coin_dx"], s["coin_d"]]


def expert_v1(s: dict, w: World) -> int:
    """expert(s, w): the deterministic rule policy from the browser.

    Kept verbatim as v1 (the original) so the browser reproduction stays
    exact; `expert` below is an alias for it. See expert_v2 for the fixed
    variant used for the second-generation training data.
    """
    if s["obs_d"] < 0.31 and abs(s["obs_dx"]) < 0.08:
        if abs(s["coin_dx"]) > 0.08 and s["coin_d"] < 0.46:
            return _sign(s["coin_dx"])
        return 1 if w.lane == 0 else (-1 if w.lane == 2 else (1 if w.step % 2 else -1))
    if s["coin_d"] < 0.58 and abs(s["coin_dx"]) > 0.08:
        return _sign(s["coin_dx"])
    return 0


# The original browser rule, unchanged. Every script that imported
# `expert` before v2 existed keeps the v1 behaviour.
expert = expert_v1


# ---------------------------------------------------------------------------
# Expert v2 (2026-11-26): destination-lane hazard check in the coin-chase
# branch. The seed-547 investigation showed v1 dies on 547 (36.0, hits at
# 53/84/100) through the same trap three times: a hazard in a side lane at
# y~0.78-0.79 plus a coin in that same lane in chase range (coin_d~0.44-0.46)
# — the ship chases the coin in, dodges out when the hazard gets close, and
# the very next step the coin rule pulls it back in while the hazard crosses
# into the collision window [0.80, 0.94]. v1's dodge rule only looks at the
# nearest hazard in the SAME lane, its coin rule never checks the destination
# lane, and it has no memory of the lane it just dodged out of. BC's ceiling
# on 547 is therefore 36.0: no imitation of v1 can beat it.
#
# Fix: before chasing a coin sideways, check the destination lane for
# hazards. If the nearest hazard there is at y >= DEST_HAZARD_Y, do not move
# into that lane — stay instead. The hazard then passes through the window
# harmlessly (the ship is not in its lane) and the coin, which trails the
# hazard, can be chased safely once the hazard has cleared.
#
# Threshold DEST_HAZARD_Y = 0.70, from the mechanics:
#   * collision window starts at y = 0.80; entity speed is
#     0.038 + min(0.018, step/22000) per step (~0.038-0.056).
#   * a hazard at y = 0.70 enters the window in ~2.6 steps and exits it in
#     ~6.3 steps; a chased coin at coin_d < 0.58 is at y > 0.34 (in the 547
#     trap y~0.47) and reaches the window in >= ~8.7 steps — i.e. AFTER a
#     y = 0.70 hazard has cleared the window. So blocking at 0.70 lets the
#     hazard pass while the ship waits, then the coin is still collectible.
#   * the 547 trap hazard was at y~0.78-0.79 at the fatal decision — well
#     above 0.70, so the check blocks exactly the fatal move.
#   * 0.70 also breaks the dodge-out / chase-back oscillation one cycle
#     after it starts: even a hazard that enters the destination lane at
#     y = 0.65 is caught the moment it reaches 0.70, before the window.
#   * a lower threshold would also block legitimate chases (a hazard at
#     y = 0.60 is ~5 steps from the window — the ship can still chase in,
#     grab the coin and dodge out). 0.70 was picked by sweeping 0.60/0.65/
#     0.70/0.75 in pure Python; see validate_expert_v2.py.
# The check uses the raw entity list (state_of only reports the NEAREST
# hazard overall, which may be in a different lane).
# ---------------------------------------------------------------------------

DEST_HAZARD_Y = 0.70


def _lane_hazard_y(w: World, lane: int):
    """y of the nearest (largest y) unhit hazard in `lane`, or None."""
    ys = [e["y"] for e in w.entities
          if not e["hit"] and e["type"] == "hazard" and e["lane"] == lane]
    return max(ys) if ys else None


def _dest_safe(w: World, dest_lane: int, threshold: float = DEST_HAZARD_Y) -> bool:
    """True if moving into dest_lane is safe from hazards there."""
    y = _lane_hazard_y(w, dest_lane)
    return y is None or y < threshold


def expert_v2(s: dict, w: World, threshold: float = DEST_HAZARD_Y) -> int:
    """v1 + destination-lane hazard check in the coin-chase branch."""
    if s["obs_d"] < 0.31 and abs(s["obs_dx"]) < 0.08:
        if abs(s["coin_dx"]) > 0.08 and s["coin_d"] < 0.46:
            return _sign(s["coin_dx"])
        return 1 if w.lane == 0 else (-1 if w.lane == 2 else (1 if w.step % 2 else -1))
    if s["coin_d"] < 0.58 and abs(s["coin_dx"]) > 0.08:
        dest = w.lane + _sign(s["coin_dx"])
        if _dest_safe(w, dest, threshold):
            return _sign(s["coin_dx"])
        return 0
    return 0


def expert_v2_mem(s: dict, w: World) -> int:
    """Variant (evaluated, NOT shipped): v1 + one-step memory — do not
    re-enter the lane dodged out of on the previous step. The memory lives
    on the World as `prev_dodge_lane` (set by the dodge branch, cleared by
    any other action). Kept for the v2-vs-memory comparison; the shipped
    fix is expert_v2, which needs no state."""
    prev = getattr(w, "prev_dodge_lane", None)
    if s["obs_d"] < 0.31 and abs(s["obs_dx"]) < 0.08:
        if abs(s["coin_dx"]) > 0.08 and s["coin_d"] < 0.46:
            a = _sign(s["coin_dx"])
        else:
            a = 1 if w.lane == 0 else (-1 if w.lane == 2 else (1 if w.step % 2 else -1))
        w.prev_dodge_lane = w.lane  # the lane we are leaving
        return a
    if s["coin_d"] < 0.58 and abs(s["coin_dx"]) > 0.08:
        dest = w.lane + _sign(s["coin_dx"])
        if prev is not None and dest == prev:
            w.prev_dodge_lane = None
            return 0
        w.prev_dodge_lane = None
        return _sign(s["coin_dx"])
    w.prev_dodge_lane = None
    return 0


def step_world(w: World, action: int) -> float:
    """stepWorld(w, action). Returns the immediate reward."""
    if w.done:
        return 0
    w.step += 1
    w.lane = int(_clamp(w.lane + action, 0, 2))
    if w.step % 8 == 0:
        spawn(w)
    speed = 0.038 + min(0.018, w.step / 22000)
    for e in w.entities:
        e["y"] += speed
    reward = 0.02
    for e in w.entities:
        if not e["hit"] and 0.80 <= e["y"] <= 0.94 and e["lane"] == w.lane:
            e["hit"] = True
            if e["type"] == "coin":
                reward += 10
                w.score += 10
                w.coins += 1
            else:
                reward -= 12
                w.score = max(0, w.score - 12)
                w.lives -= 1
                w.hits += 1
    w.entities = [e for e in w.entities if not e["hit"] and e["y"] < 1.04]
    w.score += 0.02
    w.last_reward = reward
    if w.step >= 450 or w.lives <= 0:
        w.done = True
    return reward


# ---------------------------------------------------------------------------
# Data collection
# ---------------------------------------------------------------------------

def collect_expert(seeds, total: int) -> list:
    """collectExpert(seeds, total): 34 warm-up steps per seed, then record
    (state-vector, expert action, seed) rows until `total` rows."""
    rows = []
    each = math.ceil(total / len(seeds))
    for seed in seeds:
        w = make_world(seed)
        for _ in range(34):
            step_world(w, expert(state_of(w), w))
        for i in range(each):
            if len(rows) >= total:
                break
            if w.done:
                w = make_world(seed + 997 + i)
            s = state_of(w)
            a = expert(s, w)
            rows.append({"x": vector(s), "action": a, "seed": w.seed})
            step_world(w, a)
    return rows[:total]


def collect_balanced(seeds, per_action: int) -> list:
    """collectBalanced(seeds, perAction): expert rollouts until each action
    class has `perAction` rows. Returns LEFT rows, then STAY, then RIGHT."""
    bins = {LEFT: [], STAY: [], RIGHT: []}
    si = 0
    guard = 0
    w = make_world(seeds[0])
    while (len(bins[LEFT]) < per_action or len(bins[STAY]) < per_action
           or len(bins[RIGHT]) < per_action) and guard < 60000:
        guard += 1
        if w.done:
            si = (si + 1) % len(seeds)
            w = make_world(seeds[si] + guard)
        s = state_of(w)
        a = expert(s, w)
        if len(bins[a]) < per_action:
            bins[a].append({"x": vector(s), "action": a, "seed": w.seed})
        step_world(w, a)
    return bins[LEFT] + bins[STAY] + bins[RIGHT]


def starter_rows() -> list:
    """The 180 starter demonstrations: 60 per action from 9 seeds."""
    return collect_balanced([11, 23, 37, 41, 59, 71, 83, 97, 109], 60)


# ---------------------------------------------------------------------------
# k-NN policy
# ---------------------------------------------------------------------------

class KnnPolicy:
    """trainKnn(rows, k=9): class-balanced, distance-weighted k-NN."""

    def __init__(self, rows, k: int = 9):
        self.rows = rows
        self.k = k
        counts = {a: 0 for a in ACTIONS}
        for r in rows:
            counts[r["action"]] += 1
        self.weights = {
            a: len(rows) / (3 * max(1, counts[a])) for a in ACTIONS
        }

    def predict(self, s) -> dict:
        x = s if isinstance(s, list) else vector(s)
        near = sorted(
            ({"a": r["action"],
              "d": sum((v - xi) ** 2 for v, xi in zip(r["x"], x))}
             for r in self.rows),
            key=lambda n: n["d"],
        )[: self.k]
        vote = {a: 0.0 for a in ACTIONS}
        for n in near:
            vote[n["a"]] += self.weights[n["a"]] / (0.025 + math.sqrt(n["d"]))
        total = vote[LEFT] + vote[STAY] + vote[RIGHT] or 1
        probs = {a: vote[a] / total for a in ACTIONS}
        # JS: [-1,0,1].sort((a,b)=>probs[b]-probs[a])[0] — stable, so ties
        # keep LEFT first. Python's sorted is stable too.
        action = sorted(ACTIONS, key=lambda a: -probs[a])[0]
        return {"action": action, "probs": probs,
                "nearest": near[0]["d"] if near else 0}


def train_knn(rows, k: int = 9) -> KnnPolicy:
    return KnnPolicy(rows, k)


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------

def evaluate_accuracy(model: KnnPolicy, seeds) -> float:
    """evaluateAccuracy: fraction of 600 held-out expert actions matched."""
    test = collect_expert(seeds, 600)
    ok = sum(1 for r in test if model.predict(r["x"])["action"] == r["action"])
    return ok / len(test)


def evaluate_score(model: KnnPolicy, seeds) -> float:
    """evaluateScore: mean game score over seeds, max 300 steps each."""
    total = 0.0
    for seed in seeds:
        w = make_world(seed)
        for _ in range(300):
            if w.done:
                break
            step_world(w, model.predict(state_of(w))["action"])
        total += w.score
    return total / len(seeds)


TEST_SEEDS = [503, 509, 521, 523, 541, 547, 557, 563, 577, 587,
              601, 607, 613, 617, 619, 631, 641, 643, 647, 653]
ONE_SEED = [101]
MANY_SEEDS = [101, 113, 127, 139, 151, 163, 179, 191, 211, 223, 239, 251]


def run_experiment() -> dict:
    """runExperiment from the browser: the fair 1-seed vs 12-seed test."""
    one_rows = collect_expert(ONE_SEED, 240)
    many_rows = collect_expert(MANY_SEEDS, 240)
    one = train_knn(one_rows, 9)
    many = train_knn(many_rows, 9)
    return {
        "a1": evaluate_accuracy(one, TEST_SEEDS),
        "a12": evaluate_accuracy(many, TEST_SEEDS),
        "s1": evaluate_score(one, TEST_SEEDS[:10]),
        "s12": evaluate_score(many, TEST_SEEDS[:10]),
    }


# ---------------------------------------------------------------------------
# Human-play recording rule (tick() in the browser). A row is recorded after
# a human decision when the action is not STAY, or on every even step.
# ---------------------------------------------------------------------------

def human_record_rule(action: int, step: int) -> bool:
    return action != 0 or step % 2 == 0
