// Agent Arcade three-lane game — JavaScript port of the user's validated
// Python port (agent_arcade.py), which is itself a line-for-line port of
// the original browser game (reference/game-logic.js). Same mulberry32
// RNG, same spawn/step/expert rules, so the same seed produces the same
// object sequence, expert actions and scores as the Python port.
// Verified in Node: expert_v2 mean 250.0 on the first 10 TEST_SEEDS,
// expert_v1 mean 140.79; frame renderer bit-identical to fast_arcade.py
// render_frame (see verify_arcade_game.js).
// Works in Node and in the browser (no dependencies). The TF.js page
// uses it for the live policy game and the final 5-seed eval.

"use strict";

const LEFT = -1, STAY = 0, RIGHT = 1;
const TEST_SEEDS = [503, 509, 521, 523, 541, 547, 557, 563, 577, 587,
  601, 607, 613, 617, 619, 631, 641, 643, 647, 653];
const MANY_SEEDS = [101, 113, 127, 139, 151, 163, 179, 191, 211, 223, 239, 251];

// mulberry32, exactly as in the original JS (rngFor).
function rngFor(seed) {
  let a = seed >>> 0;
  return function () {
    a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
function sign(v) { return (v > 0) - (v < 0); }

function makeWorld(seed) {
  return {
    seed, rand: rngFor(seed), step: 0, lane: 1, score: 0, lives: 3,
    entities: [], done: false, lastReward: 0, coins: 0, hits: 0,
  };
}

function spawn(w) {
  const rand = w.rand;
  const lane = Math.floor(rand() * 3);
  const type = rand() < 0.58 ? "coin" : "hazard";
  w.entities.push({ lane, type, y: -0.05, hit: false });
  if (type === "hazard" && rand() < 0.18) {
    const safe = (lane + 1 + Math.floor(rand() * 2)) % 3;
    w.entities.push({ lane: safe, type: "coin", y: -0.13, hit: false });
  }
}

function stateOf(w) {
  const ahead = w.entities.filter(e => !e.hit && e.y < 0.91);
  let obs = null, coin = null;
  for (const e of ahead) {
    if (e.type === "hazard" && (!obs || e.y > obs.y)) obs = e;
    if (e.type === "coin" && (!coin || e.y > coin.y)) coin = e;
  }
  return {
    obs_dx: obs ? (obs.lane - w.lane) / 2 : 0,
    obs_d: obs ? clamp((0.88 - obs.y) / 0.93, 0, 1) : 1,
    coin_dx: coin ? (coin.lane - w.lane) / 2 : 0,
    coin_d: coin ? clamp((0.88 - coin.y) / 0.93, 0, 1) : 1,
    player: w.lane / 2,
  };
}

function expertV1(s, w) {
  if (s.obs_d < 0.31 && Math.abs(s.obs_dx) < 0.08) {
    if (Math.abs(s.coin_dx) > 0.08 && s.coin_d < 0.46) return sign(s.coin_dx);
    return w.lane === 0 ? 1 : (w.lane === 2 ? -1 : (w.step % 2 ? 1 : -1));
  }
  if (s.coin_d < 0.58 && Math.abs(s.coin_dx) > 0.08) return sign(s.coin_dx);
  return 0;
}

const DEST_HAZARD_Y = 0.70;
function laneHazardY(w, lane) {
  let best = null;
  for (const e of w.entities) {
    if (!e.hit && e.type === "hazard" && e.lane === lane) {
      if (best === null || e.y > best) best = e.y;
    }
  }
  return best;
}
function destSafe(w, destLane, threshold) {
  const y = laneHazardY(w, destLane);
  return y === null || y < (threshold === undefined ? DEST_HAZARD_Y : threshold);
}
function expertV2(s, w, threshold) {
  if (s.obs_d < 0.31 && Math.abs(s.obs_dx) < 0.08) {
    if (Math.abs(s.coin_dx) > 0.08 && s.coin_d < 0.46) return sign(s.coin_dx);
    return w.lane === 0 ? 1 : (w.lane === 2 ? -1 : (w.step % 2 ? 1 : -1));
  }
  if (s.coin_d < 0.58 && Math.abs(s.coin_dx) > 0.08) {
    const dest = w.lane + sign(s.coin_dx);
    return destSafe(w, dest, threshold) ? sign(s.coin_dx) : 0;
  }
  return 0;
}

function stepWorld(w, action) {
  if (w.done) return 0;
  w.step += 1;
  w.lane = clamp(w.lane + action, 0, 2) | 0;
  if (w.step % 8 === 0) spawn(w);
  const speed = 0.038 + Math.min(0.018, w.step / 22000);
  for (const e of w.entities) e.y += speed;
  let reward = 0.02;
  for (const e of w.entities) {
    if (!e.hit && e.y >= 0.80 && e.y <= 0.94 && e.lane === w.lane) {
      e.hit = true;
      if (e.type === "coin") { reward += 10; w.score += 10; w.coins += 1; }
      else { reward -= 12; w.score = Math.max(0, w.score - 12); w.lives -= 1; w.hits += 1; }
    }
  }
  w.entities = w.entities.filter(e => !e.hit && e.y < 1.04);
  w.score += 0.02;
  w.lastReward = reward;
  if (w.step >= 450 || w.lives <= 0) w.done = true;
  return reward;
}

// Mean game score over seeds, max 300 steps each (evaluateScore protocol).
function evaluateScore(policy, seeds, maxSteps) {
  maxSteps = maxSteps || 300;
  let total = 0;
  for (const seed of seeds) {
    const w = makeWorld(seed);
    for (let i = 0; i < maxSteps; i++) {
      if (w.done) break;
      stepWorld(w, policy(stateOf(w), w));
    }
    total += w.score;
  }
  return total / seeds.length;
}

// --- top-down frame renderer (fast_arcade.py render_frame, HWC layout) ---
const FR_ROWS = 48, FR_COLS = 24, LANES = 3;
const LANE_W = 8, Y_MIN = -0.10, Y_MAX = 1.05;
function rowOf(y) {
  const r = Math.floor((y - Y_MIN) / (Y_MAX - Y_MIN) * FR_ROWS);
  return Math.max(0, Math.min(FR_ROWS - 1, r));
}
function colOf(lane) { return lane * LANE_W + (LANE_W >> 1); }

// Returns Float32Array (48, 24, 3) HWC: ch0 coin, ch1 hazard, ch2 player.
function renderFrame(w) {
  const img = new Float32Array(FR_ROWS * FR_COLS * 3);
  const set = (ch, r, c) => {
    if (r < 0 || r >= FR_ROWS || c < 0 || c >= FR_COLS) return;
    img[(r * FR_COLS + c) * 3 + ch] = 1;
  };
  for (const e of w.entities) {
    if (e.hit || e.y >= Y_MAX) continue;
    const r = rowOf(e.y), c = colOf(e.lane);
    const ch = e.type === "coin" ? 0 : 1;
    for (let dr = -1; dr <= 1; dr++)
      for (let dc = -1; dc <= 1; dc++) set(ch, r + dr, c + dc);
  }
  const r = rowOf(0.86), c = colOf(w.lane);
  for (let dr = -1; dr <= 1; dr++)
    for (let dc = -2; dc <= 2; dc++) set(2, r + dr, c + dc);
  return img;
}

// Node / browser dual export.
if (typeof module !== "undefined" && module.exports) {
  module.exports = { LEFT, STAY, RIGHT, TEST_SEEDS, MANY_SEEDS, rngFor,
    makeWorld, spawn, stateOf, expertV1, expertV2, stepWorld,
    evaluateScore, renderFrame, FR_ROWS, FR_COLS };
}
