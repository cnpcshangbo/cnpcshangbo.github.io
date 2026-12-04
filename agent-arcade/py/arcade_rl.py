"""Tabular Q-learning for the in-browser (Pyodide) demo.

Same algorithm + protocol as viz/train_rl.py — 1,875 states (4 sensors +
player lane) x 3 actions, epsilon-greedy, game reward only (coin +10,
hit -12, +0.02/step) — but restructured as a chunked class so the
browser can drive it episode by episode and stay responsive, and with
NO server dependency. numpy-only, runs under Pyodide.

Honest limit (same as the server version): the 4 sensors cannot express
the expert's destination-lane check, so the Q-learner cannot learn the
seed-547 trap fix. It can still learn dodge + chase from reward alone.
"""

from __future__ import annotations

import time

import numpy as np

import agent_arcade as aa

LEFT, STAY, RIGHT = -1, 0, 1
ACTIONS = (LEFT, STAY, RIGHT)

TEST_SEEDS = aa.TEST_SEEDS
MANY_SEEDS = aa.MANY_SEEDS


def _dx_idx(dx: float) -> int:
    return max(0, min(4, int(round(dx * 2)) + 2))


def _d_bin(d: float) -> int:
    return max(0, min(4, int(d * 5)))


def state_index(w: aa.World) -> int:
    s = aa.state_of(w)
    ox = _dx_idx(s["obs_dx"])
    od = _d_bin(s["obs_d"])
    cx = _dx_idx(s["coin_dx"])
    cd = _d_bin(s["coin_d"])
    lane = w.lane
    return ((((ox * 5 + od) * 5 + cx) * 5 + cd) * 3 + lane)


N_STATES = 5 * 5 * 5 * 5 * 3  # 1875


def q_policy_action(Q: np.ndarray, w: aa.World, eps: float,
                    rng: np.random.Generator) -> int:
    si = state_index(w)
    if rng.random() < eps:
        return ACTIONS[int(rng.integers(0, 3))]
    return ACTIONS[int(np.argmax(Q[si]))]


def greedy_action(Q: np.ndarray, w: aa.World) -> int:
    return ACTIONS[int(np.argmax(Q[state_index(w)]))]


def eval_greedy(Q: np.ndarray, seeds=TEST_SEEDS[:10],
                max_steps: int = 300) -> dict:
    scores = []
    for seed in seeds:
        w = aa.make_world(seed)
        for _ in range(max_steps):
            if w.done:
                break
            aa.step_world(w, greedy_action(Q, w))
        scores.append(w.score)
    return {"mean_score": float(np.mean(scores)),
            "scores": [round(s, 1) for s in scores],
            "n_seeds": len(seeds)}


def serialise_frame(w: aa.World) -> dict:
    return {
        "lane": w.lane,
        "score": round(w.score, 1),
        "lives": w.lives,
        "step": w.step,
        "ents": [[e["lane"], 1 if e["type"] == "coin" else 0,
                  round(e["y"], 3)] for e in w.entities if not e["hit"]],
    }


def _q_bars_snapshot(Q: np.ndarray) -> dict:
    si = ((((2 * 5 + 0) * 5 + 3) * 5 + 2) * 3 + 1)
    vals = [round(float(v), 2) for v in Q[si]]
    return {"state_desc": "障碍在正前方很近，金币在右边，人在中间车道",
            "values": vals, "best": int(np.argmax(Q[si]))}


def _heatmap_snapshot(Q: np.ndarray) -> dict:
    grid = []
    for od in range(5):
        row = []
        for ox in range(5):
            si = ((((ox * 5 + od) * 5 + 3) * 5 + 2) * 3 + 1)
            row.append(round(float(np.max(Q[si])), 2))
        grid.append(row)
    return {"rows": ["很近", "近", "中", "远", "很远"],
            "cols": ["左1", "左半", "正前方", "右半", "右1"],
            "grid": grid}


class QTrainer:
    def __init__(self, episodes: int = 500, chunk: int = 25,
                 alpha: float = 0.2, gamma: float = 0.98,
                 eps0: float = 1.0, eps_floor: float = 0.05,
                 eps_decay: float = 0.995, max_steps: int = 300,
                 frame_every: int = 4, stream_frames_every: int = 10,
                 seed: int = 0):
        self.episodes = episodes
        self.chunk = chunk
        self.alpha, self.gamma = alpha, gamma
        self.eps0, self.eps_floor, self.eps_decay = eps0, eps_floor, eps_decay
        self.max_steps = max_steps
        self.frame_every = frame_every
        self.stream_frames_every = stream_frames_every
        self.rng = np.random.default_rng(seed)
        self.Q = np.zeros((N_STATES, 3), dtype=np.float64)
        self.eps = eps0
        self.ep = 0
        self.t0 = time.time()

    def start_event(self):
        return {"type": "start", "episodes": self.episodes,
                "states": N_STATES, "alpha": self.alpha,
                "gamma": self.gamma}

    def train_episodes(self, n: int):
        """Run up to n episodes. Returns a list of events (episode dicts,
        plus a 'chunk' dict every `chunk` episodes)."""
        events = []
        for _ in range(n):
            if self.ep >= self.episodes:
                break
            self.ep += 1
            ep = self.ep
            w = aa.make_world(MANY_SEEDS[(ep - 1) % len(MANY_SEEDS)])
            frames = []
            want_frames = (ep % self.stream_frames_every == 0
                           or ep % self.chunk == 0 or ep == 1)
            for step in range(self.max_steps):
                if w.done:
                    break
                si = state_index(w)
                a = q_policy_action(self.Q, w, self.eps, self.rng)
                r = aa.step_world(w, a)
                si2 = state_index(w)
                best_next = float(np.max(self.Q[si2])) if not w.done else 0.0
                self.Q[si, ACTIONS.index(a)] += self.alpha * (
                    r + self.gamma * best_next
                    - self.Q[si, ACTIONS.index(a)])
                if want_frames and step % self.frame_every == 0:
                    frames.append(serialise_frame(w))
            self.eps = max(self.eps_floor, self.eps * self.eps_decay)
            ev = {"type": "episode", "ep": ep, "score": round(w.score, 1),
                  "coins": w.coins, "hits": w.hits,
                  "eps": round(self.eps, 3),
                  "steps": w.step,
                  "elapsed": round(time.time() - self.t0, 1)}
            if want_frames:
                ev["frames"] = frames
                ev["seed"] = w.seed
            events.append(ev)
            if ep % self.chunk == 0 or ep == self.episodes:
                events.append({"type": "chunk", "ep": ep,
                               "q_bars": _q_bars_snapshot(self.Q),
                               "heatmap": _heatmap_snapshot(self.Q),
                               "elapsed": round(time.time() - self.t0, 1)})
        return events

    def final_eval(self):
        ev = eval_greedy(self.Q)
        return {"type": "done", "eval": ev,
                "elapsed": round(time.time() - self.t0, 1),
                "episodes": self.episodes}


def run_full(episodes: int = 500, seed: int = 0, verbose: bool = True):
    """Blocking full run (for tests). Returns the 'done' event dict."""
    tr = QTrainer(episodes=episodes, seed=seed)
    scores = []
    t0 = time.time()
    if verbose:
        print("start", tr.start_event(), flush=True)
    while tr.ep < episodes:
        for ev in tr.train_episodes(50):
            if ev["type"] == "episode":
                scores.append(ev["score"])
                if verbose and ev["ep"] % 50 == 0:
                    last = scores[-50:]
                    print(f"ep {ev['ep']:4d}  last-50 mean "
                          f"{np.mean(last):6.1f}  eps {ev['eps']:.2f}  "
                          f"elapsed {ev['elapsed']:.1f}s", flush=True)
    done = tr.final_eval()
    if verbose:
        print(f"greedy eval first-10 test seeds: "
              f"{done['eval']['mean_score']:.1f}  "
              f"{done['eval']['scores']}", flush=True)
        print(f"total wall {time.time() - t0:.1f}s", flush=True)
    return done


if __name__ == "__main__":
    run_full()
