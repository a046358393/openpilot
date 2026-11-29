"""
Copyright (c) 2026-, Zeph Leggett.

This file is part of zoompilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

Ported to tn from zoompilot (zoompilot/openpilot main, 2026-11-26). Only change: read_level
falls back to off when the LaneChangeSmoothing param key is not registered (an install whose
libparams_c.so predates the key), so a stale build steers stock instead of crashing controlsd.

Lane-change smoothing: a user-selected lateral jerk limit on automatic lane changes.

Three rules, applied as a jerk factor on the curvature-rate limit, clipped here ahead of
clip_curvature (clip_curvature_rate):

1. Entry: while the model steers into the new lane, the curvature rate is capped at the
   selected level's fraction of the ISO limit.
2. Unwind: whenever the model moves curvature back against the entry direction (the
   arrest at the far side and the counter-steer that stops the lateral drift) the command
   is instead allowed to track the model as a first-order filter with UNWIND_TAU, up to
   UNWIND_JERK_MAX of stock. Only the jerk is tightened, never the lateral accel.
3. Release: both limits taper linearly back to stock over SMOOTH_RELEASE_T after the
   maneuver, so the final recenter is shaped instead of stepping through an open clamp.
"""
import numpy as np

from openpilot.cereal import log
from openpilot.common.params import UnknownKeyName
from openpilot.common.params import Params
from openpilot.common.realtime import DT_CTRL
from openpilot.selfdrive.controls.lib.drive_helpers import MAX_LATERAL_JERK, MIN_SPEED

LaneChangeState = log.LaneChangeState
LaneChangeDirection = log.LaneChangeDirection

# Entry jerk cap per level as a fraction of the 5 m/s^3 ISO limit. Off is stock.
# Nominal times: fast ~4.7 s, medium ~5.8 s, slow ~6.9 s, extra slow ~8 s (stock ~4 s).
LEVEL_OFF, LEVEL_FAST, LEVEL_MEDIUM, LEVEL_SLOW, LEVEL_EXTRA_SLOW = 0, 1, 2, 3, 4
LEVEL_JERK_FACTOR = {
  LEVEL_OFF: 1.0,
  LEVEL_FAST: 0.30,
  LEVEL_MEDIUM: 0.15,
  LEVEL_SLOW: 0.08,
  LEVEL_EXTRA_SLOW: 0.05,
}
# seconds added to DesireHelper's lane-change timeout, so a gentle maneuver is not
# aborted mid-change by the stock cap
LEVEL_TIME_EXTRA = {
  LEVEL_OFF: 0.0,
  LEVEL_FAST: 0.5,
  LEVEL_MEDIUM: 1.0,
  LEVEL_SLOW: 2.0,
  LEVEL_EXTRA_SLOW: 3.0,
}
LEVELS = tuple(LEVEL_JERK_FACTOR)

# Taper of the limits back to stock after the maneuver.
SMOOTH_RELEASE_T = 2.0  # s

# Unwind tracker: rate = lag / UNWIND_TAU, capped at UNWIND_JERK_MAX of the ISO limit.
UNWIND_TAU = 0.2        # s
UNWIND_JERK_MAX = 0.6

# Sign of the curvature that steers into the new lane. Curvature is positive to the right:
# controlsd negates VM.calc_curvature, whose steering angle is positive to the left.
ENTRY_SIGN = {LaneChangeDirection.left: -1.0, LaneChangeDirection.right: 1.0}


def read_level(params) -> int:
  """The clamped level setting, the single sanitization point for every consumer."""
  try:
    level = int(params.get("LaneChangeSmoothing", return_default=True) or 0)
  except (UnknownKeyName, TypeError, ValueError):
    return LEVEL_OFF
  return min(max(level, LEVELS[0]), LEVELS[-1])


def clip_curvature_rate(v_ego: float, prev_curvature: float, new_curvature: float, jerk_factor: float) -> float:
  """clip_curvature's lateral jerk clip at jerk_factor of the ISO limit, applied before it.
  jerk_factor never exceeds 1, so this window lies inside clip_curvature's own."""
  if jerk_factor >= 1.0:
    return new_curvature
  v_ego = max(v_ego, MIN_SPEED)
  max_curvature_rate = (MAX_LATERAL_JERK * jerk_factor) / (v_ego ** 2)
  return float(np.clip(new_curvature,
                       prev_curvature - max_curvature_rate * DT_CTRL,
                       prev_curvature + max_curvature_rate * DT_CTRL))


class LaneChangeSmoothing:
  """Stateful jerk-factor source for clip_curvature_rate during automatic lane changes."""

  def __init__(self):
    self.params = Params()
    self.enabled = False
    self.set_jerk = 1.0
    self.release_timer = 0.0
    self.entry_sign = 0.0
    self.jerk_factor = 1.0
    self.get_params()

  def get_params(self) -> None:
    level = read_level(self.params)
    self.enabled = level != LEVEL_OFF
    self.set_jerk = LEVEL_JERK_FACTOR[level]

  def reset(self) -> None:
    self.release_timer = 0.0
    self.entry_sign = 0.0
    self.jerk_factor = 1.0

  def update(self, CS, model_v2, lat_active: bool, new_desired_curvature: float, prev_desired_curvature: float) -> float:
    """Returns the jerk factor for clip_curvature_rate (1.0 = stock limits)."""
    if not self.enabled or not lat_active:
      self.reset()
      return 1.0

    meta = model_v2.meta
    if meta.laneChangeState in (LaneChangeState.laneChangeStarting, LaneChangeState.laneChangeFinishing):
      self.release_timer = SMOOTH_RELEASE_T
      # .raw: a capnp enum compares equal to its int but does not hash like it
      self.entry_sign = ENTRY_SIGN.get(meta.laneChangeDirection.raw, self.entry_sign)
    else:
      self.release_timer = max(self.release_timer - DT_CTRL, 0.0)

    if self.release_timer <= 0.0 or self.entry_sign == 0.0:
      self.reset()
      return 1.0

    release = 1.0 - self.release_timer / SMOOTH_RELEASE_T  # 0 in maneuver -> 1 at the end of the taper
    jerk_factor = self.set_jerk + (1.0 - self.set_jerk) * release

    lag = new_desired_curvature - prev_desired_curvature
    if lag * self.entry_sign < 0.0:
      v_ego = max(CS.vEgo, MIN_SPEED)
      track_factor = (abs(lag) / UNWIND_TAU) * v_ego ** 2 / MAX_LATERAL_JERK
      unwind_cap = UNWIND_JERK_MAX + (1.0 - UNWIND_JERK_MAX) * release
      jerk_factor = max(jerk_factor, min(unwind_cap, track_factor))

    self.jerk_factor = jerk_factor
    return jerk_factor
