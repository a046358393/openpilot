"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
from types import SimpleNamespace

from openpilot.common.realtime import DT_MDL
from openpilot.selfdrive.car.cruise import V_CRUISE_UNSET
from openpilot.sunnypilot.selfdrive.controls.lib.smart_cruise_control.lead_follow import (
  LEAD_LOST_HOLD_TIME,
  LeadCurveFollow,
)

CURVE_R150 = 1.0 / 150.0


def lead(d_rel: float, v_lead: float, present: bool = True):
  return SimpleNamespace(present=present, dRel=d_rel, vLead=v_lead)


class TestLeadCurveFollow:
  def setup_method(self):
    self.follow = LeadCurveFollow()

  def test_no_lead_keeps_curve_control(self):
    assert self.follow.update(None, 20.0, CURVE_R150, V_CRUISE_UNSET, False) == (False, False)
    assert self.follow.update(lead(30.0, 20.0, present=False), 20.0, CURVE_R150, V_CRUISE_UNSET, False) == (False, False)

  def test_followed_lead_takes_over_the_curve(self):
    assert self.follow.update(lead(30.0, 20.0), 20.0, CURVE_R150, V_CRUISE_UNSET, False) == (True, True)

  def test_distant_lead_is_not_followed(self):
    assert self.follow.update(lead(200.0, 20.0), 20.0, CURVE_R150, V_CRUISE_UNSET, False) == (False, False)

  def test_lead_too_fast_for_the_curve_keeps_vision(self):
    # 25 m/s on a 150 m radius is 4.2 m/s^2 of lateral acceleration
    ignore_vision, ignore_map = self.follow.update(lead(30.0, 25.0), 25.0, CURVE_R150, V_CRUISE_UNSET, False)
    assert not ignore_vision
    assert not ignore_map

  def test_lead_much_faster_than_map_target_keeps_map(self):
    assert self.follow.update(lead(30.0, 20.0), 20.0, 0.0, 15.0, True) == (True, False)
    assert self.follow.update(lead(30.0, 17.0), 17.0, 0.0, 15.0, True) == (True, True)

  def test_short_radar_dropout_is_bridged_then_released(self):
    self.follow.update(lead(30.0, 20.0), 20.0, CURVE_R150, V_CRUISE_UNSET, False)
    hold_frames = int(LEAD_LOST_HOLD_TIME / DT_MDL)
    for _ in range(hold_frames):
      assert self.follow.update(lead(0.0, 0.0, present=False), 20.0, CURVE_R150, V_CRUISE_UNSET, False)[0]
    for _ in range(2):
      ignore_vision, _ = self.follow.update(lead(0.0, 0.0, present=False), 20.0, CURVE_R150, V_CRUISE_UNSET, False)
    assert not ignore_vision

  def test_dropout_hands_back_at_once_when_too_fast_for_the_curve(self):
    self.follow.update(lead(30.0, 20.0), 20.0, CURVE_R150, V_CRUISE_UNSET, False)
    assert self.follow.update(lead(0.0, 0.0, present=False), 25.0, CURVE_R150, V_CRUISE_UNSET, False) == (False, False)

  def test_legacy_status_field(self):
    legacy = SimpleNamespace(status=True, dRel=30.0, vLead=20.0)
    assert self.follow.update(legacy, 20.0, CURVE_R150, V_CRUISE_UNSET, False) == (True, True)
