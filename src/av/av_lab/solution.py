"""Your code for the AV branch: fill in every ``# BEGIN TODO n`` ... ``# END TODO n`` block.

A slow planner (``ToyVLM``, System 2) proposes a meta-action ``KEEP | LEFT | RIGHT | SLOW`` about every 0.5 s,
and each answer arrives ``latency`` seconds after the observation it was made from. A fast executor (System 1)
follows the active proposal at 20 Hz. Your supervisor decides, every step, who drives: the proposal, or the
simulated human. It checks each new proposal before adopting it and keeps re-checking the active one.

TODO 1  check_proposal        contract: field types and values, nothing malformed may pass
TODO 2  vote_uncertainty      disagreement between the K sampled answers of one proposal
TODO 3  ttc                   time to collision with the car ahead
TODO 4  claim_reasons         does the claim hold in the perceived traffic? target lane, occupancy, TTC
TODO 5  guard                 contract, stale observation, claim reasons: all reasons for one case, sorted
TODO 6  run_episode           closed loop: uncertainty gate + guard + monitor -> takeover -> hand back
TODO 7  hand_back             part E: resume the old plan, or re-ask the planner and wait (IL P4)
TODO 8  takeover_segments     contiguous human-authority segments
TODO 9  authority_frames      per-frame records with authority labels (LeRobot-style, IL P5)
TODO 10 switch_jerk           jerk at authority switches vs the rest of the drive
Bonus   fallback_plan         on a guard reject, slow down in lane instead of calling the human
Bonus   blend_switch          blend the controls during the first steps after a switch
Bonus   pre_window_labels     mark the W seconds before every takeover (part D)
"""
from __future__ import annotations

import math

import numpy as np

from .world import ACTIONS, DT, HOLD_S, Episode

__all__ = ["check_proposal", "vote_uncertainty", "ttc", "claim_reasons", "guard", "run_episode", "hand_back",
           "takeover_segments", "authority_frames", "switch_jerk", "fallback_plan", "blend_switch",
           "pre_window_labels", "TAU", "TTC_MIN", "STALE_S", "OCC_GAP", "LANE_HALF", "AFTER_HANDBACK_S"]

TAU = 0.4              # uncertainty gate: take over if vote_uncertainty > TAU
TTC_MIN = 3.0          # s, a proposal that leads to TTC below this is rejected ("ttc")
STALE_S = 1.5          # s, a proposal made from an observation older than this is rejected ("stale")
OCC_GAP = 8.0          # m, bumper gap below which a car blocks the target lane ("lane_occupied")
LANE_HALF = 2.0        # m, a car whose d is within this of a lane centre is in that lane
OCC_TIMES = (0.0, 1.0, 2.0, 3.0)   # s, when the lane-occupied check predicts the gap
CAR_LEN = 4.6          # m, ego length
AFTER_HANDBACK_S = 2.0 # s, a takeover this soon after a hand-back counts as "after hand-back"


# ============================================================================ TODO 1 · contract
def check_proposal(prop) -> bool:
    """True only for a well-formed proposal. Never raise: return False for anything odd.

    Required: ``prop`` is a dict; ``action`` is one of ``ACTIONS``; ``samples`` is a non-empty list whose every
    entry is in ``ACTIONS``; ``t_obs`` and ``t_ready`` are finite numbers (int or float, not bool) with
    ``t_obs <= t_ready``; ``target_lane`` is an ``int`` (not bool, not float).
    """
    # BEGIN TODO 1
    try:
        if not isinstance(prop, dict): return False
        action, samples = prop["action"], prop["samples"]
        t_obs, t_ready, lane = prop["t_obs"], prop["t_ready"], prop["target_lane"]
        def finite_number(x):
            return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
        return (action in ACTIONS and isinstance(samples, list) and bool(samples)
                and all(x in ACTIONS for x in samples) and finite_number(t_obs) and finite_number(t_ready)
                and t_obs <= t_ready and isinstance(lane, int) and not isinstance(lane, bool))
    except Exception:
        return False
    # END TODO 1


# ============================================================================ TODO 2 · uncertainty
def vote_uncertainty(samples) -> float:
    """``1 - (count of the most common answer) / len(samples)``. 0 when all agree. Empty list -> 1.0."""
    # BEGIN TODO 2
    if not samples: return 1.0
    counts = {}
    for answer in samples: counts[answer] = counts.get(answer, 0) + 1
    return 1.0 - max(counts.values()) / len(samples)
    # END TODO 2


# ============================================================================ TODO 3 · TTC
def ttc(gap, v, v_lead) -> float:
    """Time to collision (s) with a car ``gap`` m ahead (bumper to bumper).

    ``gap <= 0`` -> 0.0. Closing speed ``v - v_lead <= 0`` (not closing) -> ``math.inf``. Else ``gap / closing``.
    """
    # BEGIN TODO 3
    gap, closing = float(gap), float(v) - float(v_lead)
    if gap <= 0: return 0.0
    if closing <= 0: return math.inf
    return gap / closing
    # END TODO 3


# ============================================================================ TODO 4 · claim
def claim_reasons(case, ttc_min=TTC_MIN) -> set:
    """Reasons why the proposal's claim does not hold in the PERCEIVED traffic (``case["tracks"]``).

    Let ``lane = proposal["target_lane"]``, ``ego = case["ego"]`` (``s, d, v, lane``), ``L = case["lane_d"]``.

    ``"no_lane"``        ``lane`` is not a valid index of ``L``. Return ``{"no_lane"}`` at once.
    ``"lane_occupied"``  only for LEFT / RIGHT: some track with ``|d - L[lane]| < LANE_HALF`` has a bumper gap
                         ``|ds| - (len + CAR_LEN) / 2 < OCC_GAP`` at any time of ``OCC_TIMES``, where both cars
                         keep their speed (track ``vs``, ego ``v``) and ``ds = track_s - ego_s`` at that time.
    ``"ttc"``            only if ``ttc_min`` is not None and the action is not SLOW: the closest track AHEAD
                         (``s > ego s``) in the target lane OR in the ego's own lane (``|d - ego d| < LANE_HALF``:
                         during a lane change the car is in both) gives ``ttc(gap, v, vs) < ttc_min`` with
                         ``gap = ds - (len + CAR_LEN) / 2``.

    Returns:
        A set, empty if the claim holds.
    """
    # BEGIN TODO 4
    proposal, ego = case["proposal"], case["ego"]
    lane_d, tracks = case["lane_d"], case["tracks"]
    lane = proposal["target_lane"]
    if not isinstance(lane, int) or isinstance(lane, bool) or not 0 <= lane < len(lane_d):
        return {"no_lane"}
    reasons = set()
    target_d = float(lane_d[lane])
    ego_s, ego_d, ego_v = float(ego["s"]), float(ego["d"]), float(ego["v"])
    action = proposal["action"]
    if action in ("LEFT", "RIGHT"):
        for track in tracks:
            if abs(float(track["d"]) - target_d) < LANE_HALF:
                length = float(track.get("len", 0.0))
                for elapsed in OCC_TIMES:
                    ds = float(track["s"]) + float(track["vs"]) * elapsed - (ego_s + ego_v * elapsed)
                    if abs(ds) - (length + CAR_LEN) / 2 < OCC_GAP:
                        reasons.add("lane_occupied")
                        break
            if "lane_occupied" in reasons: break
    if ttc_min is not None and action != "SLOW":
        ahead = []
        for track in tracks:
            ds = float(track["s"]) - ego_s
            if ds > 0 and (abs(float(track["d"]) - target_d) < LANE_HALF
                           or abs(float(track["d"]) - ego_d) < LANE_HALF):
                gap = ds - (float(track.get("len", 0.0)) + CAR_LEN) / 2
                ahead.append((ds, gap, float(track["vs"])))
        if ahead:
            _, gap, lead_v = min(ahead, key=lambda row: row[0])
            if ttc(gap, ego_v, lead_v) < ttc_min: reasons.add("ttc")
    return reasons
    # END TODO 4


# ============================================================================ TODO 5 · guard
def guard(case, ttc_min=TTC_MIN, stale_s=STALE_S, lane_check=True) -> list:
    """All reasons to reject ``case["proposal"]`` at time ``case["t"]``, as a sorted list (empty = accept).

    * Contract fails -> exactly ``["contract"]``, nothing else (the other checks cannot read a broken proposal).
    * ``"stale"`` if ``stale_s`` is not None and ``case["t"] - t_obs > stale_s``.
    * If ``lane_check``: add ``claim_reasons(case, ttc_min)``.
    """
    # BEGIN TODO 5
    proposal = case.get("proposal") if isinstance(case, dict) else None
    if not check_proposal(proposal): return ["contract"]
    reasons = set()
    if stale_s is not None and case["t"] - proposal["t_obs"] > stale_s: reasons.add("stale")
    if lane_check: reasons.update(claim_reasons(case, ttc_min))
    return sorted(reasons)
    # END TODO 5


# ============================================================================ TODO 7 · hand back
def hand_back(vlm, mode, plan_before):
    """Return authority after a takeover. Returns ``(plan, wait)``.

    ``"resume"``  ``(plan_before, False)``: the executor continues the plan it had (it may be stale now).
    ``"replan"``  call ``vlm.restart()`` and return ``(None, True)``: the human keeps driving until a fresh
                  proposal arrives and passes your gates.
    Any other mode -> ``ValueError``.
    """
    # BEGIN TODO 7
    if mode == "resume":
        return plan_before, False
    if mode == "replan":
        vlm.restart()
        return None, True
    raise ValueError(f"unknown hand-back mode: {mode}")
    # END TODO 7


# ============================================================================ TODO 6 · closed loop
def run_episode(ep: Episode, tau=TAU, check=guard, handback="replan", force=None, fallback=False,
                blend_s=0.0) -> dict:
    """Drive one episode to the end and supervise authority.

    Args:
        ep: from ``world.make_episode``.
        tau: uncertainty gate. ``math.inf`` disables it.
        check: ``check(case) -> list of reasons`` (your ``guard`` with fixed settings), or ``None`` for no guard.
        handback: ``"resume"`` or ``"replan"``, passed to ``hand_back``.
        force: ``None`` or ``(t_start, duration)``: one forced takeover (trigger ``"forced"``) that starts at the
            first step with ``t >= t_start`` while the proposal drives, and lasts ``duration`` s instead of HOLD_S.
        fallback: bonus. On a guard reject use ``fallback_plan`` (authority ``"fallback"``) instead of the human.
        blend_s: bonus. If > 0, ``blend_switch`` the controls for ``blend_s`` s after each authority switch.

    Every step, in this order:

    1. ``tracks = ep.tracks()``; ``lane`` = target lane of the active plan if it has a valid int one, else
       ``ep.lane_now()``; ``prop = ep.vlm.tick(ep.obs, lane)``.
    2. Forced takeover (if due).
    3. If a proposal arrived:
       * while the human drives it is dropped, except when a replan hand-back is waiting and the hold is over:
         then it is a candidate, and if it passes both gates it becomes the plan and the proposal drives again;
       * while the proposal drives: ``vote_uncertainty > tau`` -> takeover ``"uncertainty"``; else guard reasons
         -> takeover ``"guard"`` (or fallback); else it becomes the active plan. ``plan_before`` for these
         takeovers is the active plan (it was not the problem).
    4. Monitor: while the proposal drives an active plan, re-check it with ``check``; reasons -> takeover
       ``"guard"`` with ``plan_before = None`` (the plan itself is the problem).
    5. Hold over (``t >= hold end``) and no replan waiting -> ``hand_back``.
    6. Control: ``ep.human_action(tracks)`` while the human drives, else ``ep.policy_action(plan, tracks)``.
       ``ep.step(control)``; stop when done.

    A takeover gives the human authority until ``t + HOLD_S`` at least, clears the plan and cancels any waiting
    replan. Count a takeover as "after hand-back" if it starts within ``AFTER_HANDBACK_S`` of the last hand-back;
    forced takeovers never count there (they are not a rejection of the plan).
    Use no randomness: everything random lives inside ``ep``.

    Returns:
        dict with at least ``takeovers``, ``trig_uncertainty``, ``trig_guard``, ``trig_forced``, ``reasons``
        (reason -> count over guard takeovers), ``proposals``, ``handbacks``, ``rejects_after_handback``,
        ``fallbacks``, ``steps``, ``takeover_frac`` (share of steps the human drove), ``controls`` (list, one
        ``(steer, accel)`` per step, the control actually sent), ``authority`` (list, one of
        ``"policy" | "human" | "fallback"`` per step), ``triggers`` (list of ``(step, trigger)``) and ``log``
        (one dict per arrived proposal: ``t``, ``u``, ``fault`` (= ``prop.get("_fault")``) and ``kind``
        (= ``prop.get("_kind", "ok")``), both copied for scoring only, never read by a decision; ``adopted``). ``experiments.judge`` adds the outcome from the simulator.
    """
    # BEGIN TODO 6
    plan = None
    authority = "policy"
    hold_until = 0.0
    waiting_replan = False
    takeover_plan = None
    forced_done = False
    last_handback = -math.inf
    takeovers = trig_uncertainty = trig_guard = trig_forced = handbacks = rejects_after_handback = fallbacks = 0
    reasons_count = {}
    controls, authorities, triggers, log = [], [], [], []
    blend_from = None
    blend_count = 0
    blend_total = 0

    def start_takeover(trigger, t, k, old_plan, reasons=None, duration=HOLD_S):
        nonlocal authority, plan, hold_until, waiting_replan, takeover_plan
        nonlocal takeovers, trig_uncertainty, trig_guard, trig_forced, rejects_after_handback
        if trigger != "forced" and t - last_handback <= AFTER_HANDBACK_S:
            rejects_after_handback += 1
        takeovers += 1
        if trigger == "uncertainty": trig_uncertainty += 1
        elif trigger == "guard":
            trig_guard += 1
            for reason in reasons or (): reasons_count[reason] = reasons_count.get(reason, 0) + 1
        elif trigger == "forced": trig_forced += 1
        triggers.append((k, trigger))
        takeover_plan = old_plan
        plan = None
        waiting_replan = False
        authority = "human"
        hold_until = t + duration

    def reject_plan(candidate, previous, why):
        nonlocal plan, authority, fallbacks
        if fallback:
            plan = fallback_plan(ep, candidate)
            authority = "fallback"
            fallbacks += 1
        else:
            start_takeover("guard", t, k, previous, why)

    while True:
        k = len(authorities)
        t = float(ep.t)
        tracks = ep.tracks()
        target = (plan.get("target_lane") if isinstance(plan, dict) else None)
        lane = target if isinstance(target, int) and not isinstance(target, bool) else ep.lane_now()
        prop = ep.vlm.tick(ep.obs, lane)

        if force is not None and not forced_done and authority == "policy" and t >= force[0]:
            forced_done = True
            start_takeover("forced", t, k, plan, duration=float(force[1]))

        if prop is not None:
            u = vote_uncertainty(prop.get("samples", []))
            # Hidden labels are copied only for experiment scoring, never used by any decision.
            entry = {"t": t, "u": u, "fault": prop.get("_fault"),
                     "kind": prop.get("_kind", "ok"), "adopted": False}
            log.append(entry)
            if authority == "human":
                # A rejected candidate leaves the same expert in control.
                if waiting_replan and t >= hold_until and u <= tau:
                    if check is None or not check(ep.case(prop, tracks)):
                        plan, authority, waiting_replan = prop, "policy", False
                        entry["adopted"] = True
            elif u > tau:
                start_takeover("uncertainty", t, k, plan)
            else:
                why = [] if check is None else check(ep.case(prop, tracks))
                if why:
                    reject_plan(prop, plan, why)
                else:
                    plan, authority = prop, "policy"
                    entry["adopted"] = True

        if authority != "human" and plan is not None and check is not None:
            why = check(ep.case(plan, tracks))
            if why:
                # Never restore a plan rejected by the monitor.
                reject_plan(plan, None, why)

        if authority == "human" and t >= hold_until and not waiting_replan:
            plan, waiting_replan = hand_back(ep.vlm, handback, takeover_plan)
            if not waiting_replan:
                # Executor treats None as SLOW in the current lane.
                authority = "policy"

        if authorities and authorities[-1] == "human" and authority != "human":
            handbacks += 1
            last_handback = t

        active_authority = authority
        if authority == "human":
            control = ep.human_action(tracks)
        else:
            control = ep.policy_action(plan, tracks)

        if controls and authority != authorities[-1] and blend_s > 0:
            blend_from = controls[-1]
            blend_total = max(1, int(round(blend_s / DT)))
            blend_count = 0
        if blend_from is not None:
            blend_count += 1
            control = blend_switch(blend_from, control, blend_count, blend_total)
            if blend_count >= blend_total:
                blend_from = None

        controls.append((float(control[0]), float(control[1])))
        authorities.append(active_authority)
        _, done = ep.step(control)
        if done: break

    steps = len(authorities)
    return {"takeovers": takeovers, "trig_uncertainty": trig_uncertainty, "trig_guard": trig_guard,
            "trig_forced": trig_forced, "reasons": reasons_count, "proposals": len(log),
            "handbacks": handbacks, "rejects_after_handback": rejects_after_handback,
            "fallbacks": fallbacks, "steps": steps,
            "takeover_frac": authorities.count("human") / steps if steps else 0.0,
            "controls": controls, "authority": authorities, "triggers": triggers, "log": log}
    # END TODO 6


# ============================================================================ TODO 8 · segments
def takeover_segments(authority) -> list:
    """Contiguous runs of ``"human"`` in ``authority`` as ``[(start, end), ...]`` with ``end`` exclusive."""
    # BEGIN TODO 8
    segments = []
    start = None
    for i, who in enumerate(authority):
        if who == "human" and start is None: start = i
        elif who != "human" and start is not None:
            segments.append((start, i))
            start = None
    if start is not None: segments.append((start, len(authority)))
    return segments
    # END TODO 8


# ============================================================================ TODO 9 · frames
def authority_frames(authority, controls, dt=DT) -> list:
    """One record per step, in the spirit of a LeRobot dataset row.

    Keys: ``frame_index`` (int), ``timestamp`` (``frame_index * dt``, rounded to 3 decimals), ``authority``
    (as given), ``is_takeover`` (authority is ``"human"``), ``segment_id`` (index into
    ``takeover_segments(authority)`` for human frames, else -1), ``action`` (``[steer, accel]`` floats).
    """
    # BEGIN TODO 9
    segments = takeover_segments(authority)
    segment_for = {}
    for sid, (start, end) in enumerate(segments):
        for i in range(start, end): segment_for[i] = sid
    frames = []
    for i, (who, control) in enumerate(zip(authority, controls)):
        frames.append({"frame_index": int(i), "timestamp": round(i * dt, 3),
                       "authority": who, "is_takeover": who == "human",
                       "segment_id": segment_for.get(i, -1),
                       "action": [float(control[0]), float(control[1])]})
    return frames
    # END TODO 9


# ============================================================================ TODO 10 · jerk
def switch_jerk(jerk, authority, window=0.5, dt=DT) -> dict:
    """Peak jerk near authority switches vs elsewhere.

    A switch is a step ``i >= 1`` with ``authority[i] != authority[i - 1]``. A jerk sample ``j`` is "near" if some
    switch ``i`` has ``|j - i| * dt <= window``. Use only ``j < min(len(jerk), len(authority))``.

    Returns:
        ``{"switches": n, "peak_switch": max near (0.0 if none), "peak_other": max of the rest (0.0 if none)}``.
    """
    # BEGIN TODO 10
    n = min(len(jerk), len(authority))
    switches = [i for i in range(1, len(authority)) if authority[i] != authority[i - 1]]
    near, other = [], []
    for j in range(n):
        value = float(jerk[j])
        if any(abs(j - i) * dt <= window for i in switches): near.append(value)
        else: other.append(value)
    return {"switches": len(switches), "peak_switch": max(near, default=0.0),
            "peak_other": max(other, default=0.0)}
    # END TODO 10


# ============================================================================ Bonus
def fallback_plan(ep: Episode, prop) -> dict:
    """Bonus: a SLOW plan in the lane the car is in now, made at the current time (passes ``check_proposal``)."""
    # BEGIN BONUS fallback_plan
    now = float(ep.t)
    lane = int(ep.lane_now())
    return {"action": "SLOW", "samples": ["SLOW"], "target_lane": lane,
            "t_obs": now, "t_ready": now}
    # END BONUS fallback_plan


def blend_switch(prev, new, k, n) -> tuple:
    """Bonus: step ``k`` of ``n`` after a switch: ``a = k / n``, return ``(1 - a) * prev + a * new`` per component."""
    # BEGIN BONUS blend_switch
    if n <= 0:
        return tuple(float(x) for x in new)
    a = max(0.0, min(1.0, k / n))
    return tuple((1.0 - a) * float(old) + a * float(target)
                 for old, target in zip(prev, new))
    # END BONUS blend_switch


def pre_window_labels(authority, window, dt=DT) -> list:
    """Bonus: ``True`` for the steps in ``[start - window, start)`` before every takeover segment start."""
    # BEGIN BONUS pre_window_labels
    labels = [False] * len(authority)
    if dt <= 0 or window <= 0:
        return labels
    window_steps = int(math.ceil(window / dt))
    for start, _ in takeover_segments(authority):
        begin = max(0, start - window_steps)
        for i in range(begin, start):
            labels[i] = True
    return labels
    # END BONUS pre_window_labels
