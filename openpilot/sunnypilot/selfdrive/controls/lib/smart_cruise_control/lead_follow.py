"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.

Lead-aware curve speed: while following a lead vehicle through a curve, the
lead already sets a safe speed, so the vision and map curve targets stand down
and the car simply follows the lead. Without a lead, the curve targets work as
before.

The curve targets stay in charge when the lead is taking the curve faster than
is comfortable (a fast lead must not pull the car into a sharp curve), and
they come back as soon as the lead is lost. A short hold bridges the radar
dropouts that are common in curves, but only while the car's own speed is
still comfortable for the curve ahead.
"""
from openpilot.common.realtime import DT_MDL

LEAD_FOLLOW_TIME_GAP = 3.0       # s, a lead within this time gap (plus the buffer) counts as followed
LEAD_FOLLOW_DIST_BUFFER = 10.0   # m
LEAD_CURVE_MAX_LAT_ACC = 3.0     # m/s^2, above this at the lead's speed the vision curve target stays active
LEAD_MAP_SPEED_MARGIN = 1.2      # the map target stays active if the lead is faster than this multiple of it
LEAD_LOST_HOLD_TIME = 1.0        # s, bridge short radar dropouts in curves


def _lead_present(lead) -> bool:
  for name in ('present', 'status'):
    value = getattr(lead, name, None)
    if value is not None:
      return bool(value)
  return False


def is_following_lead(lead, v_ego: float) -> bool:
  if lead is None or not _lead_present(lead):
    return False
  d_rel = float(getattr(lead, 'dRel', 1e6))
  return 0. < d_rel < v_ego * LEAD_FOLLOW_TIME_GAP + LEAD_FOLLOW_DIST_BUFFER


def curve_ok_at_speed(v: float, curvature: float) -> bool:
  return v * v * max(curvature, 0.) <= LEAD_CURVE_MAX_LAT_ACC


class LeadCurveFollow:
  def __init__(self):
    self.following = False
    self.frames_since_lead = int(LEAD_LOST_HOLD_TIME / DT_MDL) + 1
    self.last_v_lead = 0.
    self.ignore_vision = False
    self.ignore_map = False

  def update(self, lead, v_ego: float, vision_curvature: float, map_v_target: float, map_active: bool) -> tuple[bool, bool]:
    if is_following_lead(lead, v_ego):
      self.following = True
      self.frames_since_lead = 0
      self.last_v_lead = max(float(getattr(lead, 'vLead', v_ego)), 0.)
      v_check = self.last_v_lead
    else:
      self.frames_since_lead += 1
      if self.frames_since_lead * DT_MDL > LEAD_LOST_HOLD_TIME:
        self.following = False
      # during the hold the lead is unseen: judge the curve at our own speed
      v_check = v_ego

    if not self.following:
      self.ignore_vision = self.ignore_map = False
      return self.ignore_vision, self.ignore_map

    self.ignore_vision = curve_ok_at_speed(v_check, vision_curvature)
    self.ignore_map = self.ignore_vision and (not map_active or v_check <= map_v_target * LEAD_MAP_SPEED_MARGIN)
    return self.ignore_vision, self.ignore_map
