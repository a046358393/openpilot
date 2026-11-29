"""
Copyright (c) 2026-, Zeph Leggett.

This file is part of zoompilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

Ported to tn: pytest-free (pytest.approx -> approx helper, plain classes -> unittest), the sign
test uses a Toyota instead of a Mazda, and read_level's unknown-key fallback is covered.
"""
import math
import unittest
from types import SimpleNamespace

import numpy as np

from opendbc.car.car_helpers import interfaces
from opendbc.car.toyota.values import CAR as TOYOTA
from opendbc.car.vehicle_model import VehicleModel
from openpilot.cereal import log, messaging
from openpilot.common.params import Params, UnknownKeyName
from openpilot.common.realtime import DT_CTRL
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.lib.drive_helpers import clip_curvature, MAX_LATERAL_JERK
from openpilot.sunnypilot.selfdrive.controls.lib.lane_change_smoothing import (
  ENTRY_SIGN, LaneChangeSmoothing, clip_curvature_rate, read_level, LEVEL_JERK_FACTOR, LEVEL_TIME_EXTRA,
  LEVELS, LEVEL_OFF, LEVEL_FAST, LEVEL_MEDIUM, LEVEL_EXTRA_SLOW, UNWIND_JERK_MAX, SMOOTH_RELEASE_T,
)

LaneChangeState = log.LaneChangeState
LaneChangeDirection = log.LaneChangeDirection

LANE_WIDTH = 3.5  # m


def approx(a, b, rel=1e-6, abs_tol=1e-12):
  return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


def make_cs(v_ego):
  return SimpleNamespace(vEgo=v_ego)


def make_model(state=LaneChangeState.off, direction=LaneChangeDirection.none):
  # a real modelV2, as controlsd gets it: its enums compare equal to ints but do not hash like them
  msg = messaging.new_message('modelV2')
  msg.modelV2.meta.laneChangeState = state
  msg.modelV2.meta.laneChangeDirection = direction
  return msg.modelV2


LEFT_STARTING = make_model(LaneChangeState.laneChangeStarting, LaneChangeDirection.left)
LEFT_FINISHING = make_model(LaneChangeState.laneChangeFinishing, LaneChangeDirection.left)
RIGHT_STARTING = make_model(LaneChangeState.laneChangeStarting, LaneChangeDirection.right)
OFF = make_model()


class TestLevelMapping(unittest.TestCase):
  def test_levels_are_contiguous_indices(self):
    # the UIs store the position in their label lists, so the levels must be 0..n-1
    assert LEVELS == tuple(range(len(LEVELS)))
    assert LEVELS[0] == LEVEL_OFF

  def test_every_level_is_slower_than_stock(self):
    assert LEVEL_JERK_FACTOR[LEVEL_OFF] == 1.0
    factors = [LEVEL_JERK_FACTOR[lv] for lv in LEVELS[1:]]
    assert all(0.0 < f <= 0.4 for f in factors)
    assert factors == sorted(factors, reverse=True)  # fast -> extra slow tightens
    assert LEVEL_JERK_FACTOR[LEVEL_FAST] < UNWIND_JERK_MAX

  def test_time_extra_grows_with_gentleness(self):
    extras = [LEVEL_TIME_EXTRA[lv] for lv in LEVELS]
    assert extras == sorted(extras)
    assert extras[0] == 0.0

  def test_read_level_clamps(self):
    params = SimpleNamespace(get=lambda key, return_default=True: 99)
    assert read_level(params) == LEVEL_EXTRA_SLOW
    params = SimpleNamespace(get=lambda key, return_default=True: -3)
    assert read_level(params) == LEVEL_OFF

  def test_read_level_unknown_key_is_off(self):
    # a libparams_c.so built before the key existed: steer stock, do not crash controlsd
    def raise_unknown(key, return_default=True):
      raise UnknownKeyName(key)
    assert read_level(SimpleNamespace(get=raise_unknown)) == LEVEL_OFF
    assert read_level(SimpleNamespace(get=lambda key, return_default=True: None)) == LEVEL_OFF


class TestLaneChangeSmoothing(OpenpilotTestCase):
  def setup_method(self):
    self.params = Params()
    self.params.put("LaneChangeSmoothing", LEVEL_MEDIUM, block=True)
    self.lcs = LaneChangeSmoothing()

  def update(self, model, new_k, prev_k, v_ego=15.0, lat_active=True):
    return self.lcs.update(make_cs(v_ego), model, lat_active, new_k, prev_k)

  def test_disabled_returns_stock(self):
    self.params.put("LaneChangeSmoothing", LEVEL_OFF, block=True)
    self.lcs.get_params()
    assert self.update(LEFT_STARTING, 0.002, 0.0) == 1.0

  def test_stock_outside_lane_change(self):
    assert self.update(OFF, 0.002, 0.0) == 1.0

  def test_clamped_during_maneuver(self):
    jf = self.update(LEFT_STARTING, -0.001, 0.0)
    assert approx(jf, self.lcs.set_jerk)
    assert jf < 0.2  # the default level is a real clamp

  def test_finishing_state_keeps_clamp(self):
    jf = self.update(LEFT_FINISHING, -0.001, 0.0)
    assert approx(jf, self.lcs.set_jerk)

  def test_lateral_inactive_resets(self):
    self.update(LEFT_STARTING, 0.001, 0.0)
    assert self.update(LEFT_STARTING, 0.001, 0.0, lat_active=False) == 1.0
    assert self.lcs.release_timer == 0.0 and self.lcs.entry_sign == 0.0
    assert self.update(OFF, 0.001, 0.0) == 1.0

  def test_taper_back_to_stock_after_maneuver(self):
    self.update(LEFT_STARTING, 0.001, 0.0)
    jfs = [self.update(OFF, 0.0, 0.0) for _ in range(int(SMOOTH_RELEASE_T / DT_CTRL) + 10)]
    assert jfs[-1] == 1.0
    assert all(b >= a - 1e-9 for a, b in zip(jfs[:-1], jfs[1:], strict=True))  # monotonic release

  def test_unwind_tracks_the_model(self):
    self.update(LEFT_STARTING, -0.001, 0.0)
    small = self.update(LEFT_STARTING, 0.001, 0.0)
    large = self.update(LEFT_STARTING, 0.005, 0.0)
    assert self.lcs.set_jerk < small < large <= UNWIND_JERK_MAX + 1e-9

  def test_unwind_direction_follows_lane_change_direction(self):
    self.update(RIGHT_STARTING, 0.001, 0.0)
    assert self.update(RIGHT_STARTING, -0.005, 0.0) > self.lcs.set_jerk
    assert approx(self.update(RIGHT_STARTING, 0.005, 0.0), self.lcs.set_jerk)
    self.lcs.reset()
    self.update(LEFT_STARTING, -0.001, 0.0)
    assert self.update(LEFT_STARTING, 0.005, 0.0) > self.lcs.set_jerk
    assert approx(self.update(LEFT_STARTING, -0.005, 0.0), self.lcs.set_jerk)

  def test_unwind_is_continuous_in_lag(self):
    self.update(LEFT_STARTING, -0.001, 0.0)
    assert abs(self.update(LEFT_STARTING, 1e-6, 0.0) - self.lcs.set_jerk) <= 1e-3

  def test_unwind_stays_armed_through_release(self):
    self.update(LEFT_STARTING, -0.001, 0.0)
    for _ in range(10):
      self.update(OFF, 0.0, 0.0)
    assert self.update(OFF, 0.005, 0.0) > self.lcs.set_jerk

  def test_rate_clip_scales_with_factor(self):
    full, _ = clip_curvature(15.0, 0.0, 0.01, 0.0)
    half, _ = clip_curvature(15.0, 0.0, clip_curvature_rate(15.0, 0.0, 0.01, 0.5), 0.0)
    assert approx(half, full / 2)
    assert clip_curvature_rate(15.0, 0.0, 0.01, 1.0) == 0.01  # stock: clip_curvature's own clip

  def test_rate_clip_is_inside_clip_curvatures(self):
    rng = np.random.default_rng(0)
    for jf in (*[LEVEL_JERK_FACTOR[lv] for lv in LEVELS[1:]], UNWIND_JERK_MAX, 0.999):
      for _ in range(200):
        v, roll = rng.uniform(0.0, 40.0), rng.normal(0.0, 0.05)
        prev = rng.normal(0.0, 0.02)
        new = prev + rng.normal(0.0, 0.002) * rng.choice([0.01, 1.0, 100.0])
        pre = clip_curvature_rate(v, prev, new, jf)
        out, limited = clip_curvature(v, prev, pre, roll)
        rate = MAX_LATERAL_JERK / max(v, 1.0) ** 2 * DT_CTRL
        assert abs(pre - prev) <= jf * rate * (1 + 1e-12)
        assert limited == (out != pre)


class TestClosedLoop(OpenpilotTestCase):
  """A toy right lane change: the planner is a PD on the remaining lateral offset, the car
  follows the clipped curvature command, and the lane-change state machine flips on the lane
  line and at the new center."""

  V_EGO = 25.0
  A_MAX = 1.5  # m/s^2
  T_MAX = 20.0

  def simulate(self, smoothing):
    y, y_dot, k_cmd = 0.0, 0.0, 0.0
    state = LaneChangeState.laneChangeStarting
    jerks, entry_jerks, t_done = [], [], None
    for i in range(int(self.T_MAX / DT_CTRL)):
      t = i * DT_CTRL
      err = LANE_WIDTH - y
      if state == LaneChangeState.laneChangeStarting and y > LANE_WIDTH / 2:
        state = LaneChangeState.laneChangeFinishing
      elif state == LaneChangeState.laneChangeFinishing and abs(err) < 0.15 and abs(y_dot) < 0.15:
        state = LaneChangeState.off
        t_done = t_done or t
      a_des = float(np.clip(1.0 * err - 1.8 * y_dot, -self.A_MAX, self.A_MAX))
      k_model = a_des / self.V_EGO ** 2
      jf = 1.0
      if smoothing is not None:
        jf = smoothing.update(make_cs(self.V_EGO), make_model(state, LaneChangeDirection.right), True, k_model, k_cmd)
      k_next, _ = clip_curvature(self.V_EGO, k_cmd, clip_curvature_rate(self.V_EGO, k_cmd, k_model, jf), 0.0)
      jerks.append(abs(k_next - k_cmd) / DT_CTRL * self.V_EGO ** 2)
      if t < 0.5:
        entry_jerks.append(jerks[-1])
      k_cmd = k_next
      y_dot += k_cmd * self.V_EGO ** 2 * DT_CTRL
      y += y_dot * DT_CTRL
    return y, max(jerks), t_done, max(entry_jerks)

  def setup_method(self):
    self.params = Params()

  def test_smoothed_lane_change_completes_without_snap(self):
    y_stock, jerk_stock, t_stock, _ = self.simulate(None)
    assert t_stock is not None
    for level in LEVELS[1:]:
      self.params.put("LaneChangeSmoothing", level, block=True)
      lcs = LaneChangeSmoothing()
      y, jerk, t_done, entry_jerk = self.simulate(lcs)
      assert t_done is not None, f"level {level} never settled"
      assert t_done >= t_stock
      assert abs(y - LANE_WIDTH) < 0.2, f"level {level} ended {y:.2f} m"
      assert jerk <= UNWIND_JERK_MAX * MAX_LATERAL_JERK + 1e-6
      assert jerk < jerk_stock
      assert entry_jerk <= LEVEL_JERK_FACTOR[level] * MAX_LATERAL_JERK + 1e-6, f"level {level} entry is not capped"


class TestSignConvention(OpenpilotTestCase):
  """ENTRY_SIGN against sources that do not share its assumption."""

  def test_entry_sign_matches_controlsd_curvature(self):
    CP = interfaces[TOYOTA.TOYOTA_COROLLA_TSS2].get_non_essential_params(TOYOTA.TOYOTA_COROLLA_TSS2)
    VM = VehicleModel(CP)
    steer_left = math.radians(10.0)  # carState.steeringAngleDeg is positive to the left
    curvature_left = -VM.calc_curvature(steer_left, 20.0, 0.0)  # controlsd's controlsState.curvature
    assert np.sign(curvature_left) == ENTRY_SIGN[LaneChangeDirection.left]
    assert np.sign(-curvature_left) == ENTRY_SIGN[LaneChangeDirection.right]

  def test_right_change_in_a_right_curve_arrests(self):
    Params().put("LaneChangeSmoothing", LEVEL_EXTRA_SLOW, block=True)
    lcs = LaneChangeSmoothing()
    v, k_curve = 32.0, 5.5e-4
    cap = LEVEL_JERK_FACTOR[LEVEL_EXTRA_SLOW] * MAX_LATERAL_JERK
    k_cmd, gaps = k_curve, []
    for i in range(int(4.5 / DT_CTRL)):
      t = i * DT_CTRL
      k_model = 12e-4 if t < 1.0 else float(np.interp(t, [1.0, 4.5], [12e-4, -6e-4]))
      jf = lcs.update(make_cs(v), RIGHT_STARTING, True, k_model, k_cmd)
      k_next, _ = clip_curvature(v, k_cmd, clip_curvature_rate(v, k_cmd, k_model, jf), 0.0)
      if t < 1.0:
        assert (k_next - k_cmd) / DT_CTRL * v ** 2 <= cap + 1e-6  # entry holds the level's cap
      elif k_model < k_cmd:
        gaps.append((k_next - k_model) * v ** 2)
      k_cmd = k_next
    assert gaps and max(gaps[20:]) < 0.2  # m/s^2: the command follows the model down


if __name__ == "__main__":
  unittest.main()
