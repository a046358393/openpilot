"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
import numpy as np

from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.common.realtime import DT_MDL
from openpilot.sunnypilot.modeld_v2.constants import ModelConstants

LANE_WIDTH_DEFAULT = 3.6  # m
LANE_WIDTH_CLIP = (2.8, 4.5)  # m
LOOKAHEAD_TIME = 1.5  # s
MIN_LOOKAHEAD = 10.0  # m
MIN_SPEED = 5.0  # m/s
LINE_STD = (0.2, 0.6)
POINT_STD = 0.1
YIELD = (0.2, 0.45)
X_IDXS = np.array(ModelConstants.X_IDXS)

# tn: keep left of centre in two places (Altis driver, Taiwan, 2026-12-05). Model frame: y > 0 is right, so a left bias is
# negative. Both only steer the centre Blendful fits to; when Blendful yields (going around, lines dropping) so does this.
#  - city, rightmost lane: away from parked cars and scooters at the kerb ("the scooters come too close")
#  - highway, leftmost (inner) lane: a little toward the median
HALF_CAR = 0.89                      # m, Corolla Altis is 1.78 m wide
EDGE_STD_MAX = 0.6                   # m: a road edge less sure than this is not used
EDGE_NO_LANE = 2.2                   # m: a road edge this close past our lane line leaves no lane on that side
CITY_BIAS = 0.20                     # m left
CITY_MIN_GAP = 0.35                  # m kept between the car's left side and the left line
CITY_V = ([12., 15., 55., 60.], [0., 1., 1., 0.])  # km/h -> share
HW_BIAS = 0.20                       # m left
HW_MIN_GAP = 0.50                    # m kept between the car's left side and the left line
HW_V = ([65., 75.], [0., 1.])        # km/h -> share
BIAS_RATE = 0.05                     # m/s: 0.20 m builds or fades over 4 s


class Blendful:
  def __init__(self):
    self.lane_width = FirstOrderFilter(LANE_WIDTH_DEFAULT, 10.0, DT_MDL, initialized=False)
    self.line_gone = FirstOrderFilter(np.zeros(2), 2.0, DT_MDL)
    self.line_probs_slow = FirstOrderFilter(np.zeros(2), 3.0, DT_MDL)
    self.line_probs = FirstOrderFilter(np.zeros(2), 0.5, DT_MDL)
    self.usual_offset = FirstOrderFilter(0.0, 10.0, DT_MDL, initialized=False)
    self.going_around = False
    self.since_turning = 0.0
    self.trust = 0.0
    self.line_trust = 0.0
    self.dk = 0.0 # delta kappa; difference between lane center and model plan
    self.l_prob = 0.0
    self.r_prob = 0.0
    self.model_curvature = 0.0
    self.smooth = 0.0 # smooths the correction target below .53 lat accel
    self.curvature = 0.0
    self.bias = 0.0  # tn: m, lateral shift of the centre Blendful fits to (negative = left)
    self.bias_kind = ''  # tn: 'city' / 'highway' / '' for the debug

  def update(self, model_output: dict[str, np.ndarray], v_ego: float, active: bool, model_curvature: float, enabled: bool = True) -> float:
    self.l_prob = self.r_prob = 0.0
    self.model_curvature = model_curvature
    if not enabled:
      if self.curvature or self.trust:
        self.__init__()
      return 0.0
    fading = not active or v_ego < MIN_SPEED
    if fading:
      self.trust = self.line_trust = 0.0
      self.usual_offset.initialized = False
      self.lane_width.initialized = False
      self.going_around = False
      self.bias = 0.0
      self.bias_kind = ''
    target = 0.0 if fading else self._target(model_output, v_ego, model_curvature)
    target = self.smooth = self.smooth + (target - self.smooth) * DT_MDL / (DT_MDL + np.interp(abs(model_curvature) * v_ego ** 2, [0.18, 0.53], [0.5, 0.0]))
    build = 0.5 / max(v_ego, 1.0) ** 2 * DT_MDL  # jerk over 1 second
    release = (0.5 if fading else 2.0) / max(v_ego, 1.0) ** 2 * DT_MDL  # lets go fast, but past zero it builds like any other pull
    k = self.curvature
    self.curvature = float(np.clip(target, max(k - release, -build) if k > 0 else k - build, min(k + release, build) if k < 0 else k + build))
    return self.curvature

  def _target(self, model_output: dict[str, np.ndarray], v_ego: float, model_curvature: float) -> float:
    lookahead = max(v_ego * LOOKAHEAD_TIME, MIN_LOOKAHEAD)
    lines = model_output['lane_lines'][0, :, :, 0]
    stds = model_output['lane_lines_stds'][0, :, :, 0]

    lone_weight = np.interp(abs(model_curvature) * v_ego ** 2, [0.18, 0.53], [0.5, 1.0])  # 0.5 on straights, 1.0 in curves
    probs = self.line_probs.update(model_output['lane_lines_prob'][0, 1::2][1:3])
    absent = (probs < 0.3) & (lone_weight > 0.5)
    gone = self.line_gone.update((model_output['lane_lines_prob'][0, 1::2][1:3] < 0.3).astype(float))
    missing = np.where(absent, 1.0, gone)
    dropping = bool(np.any((probs < 0.6 * self.line_probs_slow.update(model_output['lane_lines_prob'][0, 1::2][1:3])) & ~absent))
    l_prob = float(probs[0] * np.interp(np.interp(0.5 * lookahead, X_IDXS, stds[1]), LINE_STD, [1.0, 0.0]))
    r_prob = float(probs[1] * np.interp(np.interp(0.5 * lookahead, X_IDXS, stds[2]), LINE_STD, [1.0, 0.0]))
    self.l_prob, self.r_prob = l_prob, r_prob
    # one line steadily on its own still centers at lone_weight. a line that is disappearing gives control back to laneless
    if missing[1] > 0.8 and l_prob > 0.5:
      lane_trust = l_prob * lone_weight
    elif missing[0] > 0.8 and r_prob > 0.5:
      lane_trust = r_prob * lone_weight
    elif dropping:
      lane_trust = min(l_prob, r_prob)
    else:
      lane_trust = l_prob + r_prob - l_prob * r_prob
    if lone_weight > 0.5 and lane_trust < self.line_trust:
      lane_trust = self.line_trust + (lane_trust - self.line_trust) * DT_MDL / (lone_weight - 0.5 + DT_MDL)
    self.line_trust = lane_trust
    if lane_trust <= 0.0:
      self.trust = 0.0
      return 0.0
    if l_prob + r_prob <= 0.0:  # keep the last fit while trust lets go
      self.trust = min(self.trust, lane_trust)
      return float(self.trust * self.dk)

    win = (X_IDXS >= 0.5 * lookahead) & (X_IDXS <= 1.5 * lookahead)
    x = X_IDXS[win]
    half_width = self.lane_width.x / 2
    if l_prob * r_prob > 0.5:
      width = np.interp(lookahead, X_IDXS, lines[2]) - np.interp(lookahead, X_IDXS, lines[1])
      self.lane_width.update(float(np.clip(width, *LANE_WIDTH_CLIP)))
      half_width = np.clip(lines[2, win] - lines[1, win], *LANE_WIDTH_CLIP) / 2
    l_var = stds[1, win] ** 2 / max(l_prob, 1e-4)
    r_var = stds[2, win] ** 2 / max(r_prob, 1e-4)
    center = (r_var * (lines[1, win] + half_width) + l_var * (lines[2, win] - half_width)) / (l_var + r_var)
    weight = 1.0 / (l_var * r_var / (l_var + r_var) + POINT_STD ** 2)

    # Fit curvature to place the plant in center: e ~ dk x^2 / 2
    plan_x = np.interp(x, model_output['plan'][0, :, 0], model_output['plan'][0, :, 1])
    plan_share = np.interp(abs(model_curvature) * lookahead ** 2 / 2, [0.5, 2.0], [0.3, 0.5]) # up to 50% plan y vs curvature parabola in sharp curves
    # tn: the side bias moves only the point fitted to; the yield checks below keep the true centre
    self._update_bias(model_output, lines, l_prob, r_prob, lookahead, v_ego)
    error = np.clip(center + self.bias - ((1 - plan_share) * model_curvature * x ** 2 / 2 + plan_share * plan_x), -1.0, 1.0)
    dk = 2.0 * np.sum(weight * error * x ** 2) / np.sum(weight * x ** 4)

    # A model planning to end up further from its usual spot in the lane than the plant is now is likely going around something
    hw_now = np.clip(lines[2, 0] - lines[1, 0], *LANE_WIDTH_CLIP) / 2 if l_prob * r_prob > 0.5 else self.lane_width.x / 2
    center_now = (l_prob * (lines[1, 0] + hw_now) + r_prob * (lines[2, 0] - hw_now)) / (l_prob + r_prob)
    plan_y = np.interp(lookahead, model_output['plan'][0, :, 0], model_output['plan'][0, :, 1])
    offset = plan_y - np.interp(lookahead, x, center)
    if min(gone) > 0.5:  # both lines gone: turns, intersections, relearn ideal model position
      self.usual_offset.initialized = False
    usual = self.usual_offset.x if self.usual_offset.initialized else offset
    swerve = abs(offset - usual) - 0.25 * abs(model_curvature) * lookahead ** 2 / 2
    away = swerve - abs(-center_now - usual)
    lane_curvature = 2.0 * np.polyfit(x, center, 2)[0]
    inside_curve = abs(lane_curvature) * lookahead ** 2 / 2 > 0.1 and (offset - usual) * lane_curvature > 0
    self.since_turning = 0.0 if abs(model_curvature) * lookahead ** 2 / 2 > 0.5 else self.since_turning + DT_MDL
    if inside_curve:
      self.going_around = False
    elif away > YIELD[0] and self.since_turning > 2.0:
      self.going_around = True
    elif swerve < YIELD[0] / 2:
      self.going_around = False
    self.usual_offset.update_alpha(20.0 if self.going_around else 10.0)
    self.usual_offset.update(offset)

    if inside_curve:
      lane_trust *= np.interp(abs(offset) - abs(center_now) - 0.25 * abs(model_curvature) * lookahead ** 2 / 2, (0.5, 1.0), [1.0, 0.0])
    else:
      lane_trust *= np.interp(swerve, (YIELD[0] / 2, YIELD[0]), [1.0, 0.0]) if self.going_around else np.interp(away, YIELD, [1.0, 0.0])

    if lane_trust < self.trust:
      dk = float(np.clip(dk, min(self.dk, 0.0), max(self.dk, 0.0)))
    self.trust = lane_trust if lane_trust < self.trust else self.trust + (lane_trust - self.trust) * DT_MDL / (1.5 + DT_MDL)
    self.dk = dk
    return float(self.trust * dk)

  def _side_bias(self, model_output: dict[str, np.ndarray], lines: np.ndarray, l_prob: float, r_prob: float,
                 lookahead: float, v_ego: float) -> tuple[float, str]:
    """tn: wanted shift of the centre (negative = left) and which rule asked for it."""
    if 'road_edges' not in model_output:
      return 0.0, ''
    kph = v_ego * 3.6
    edges = model_output['road_edges'][0, :, :, 0]
    edge_ok = model_output['road_edges_stds'][0, :, 0, 0] < EDGE_STD_MAX
    ll = float(np.interp(lookahead, X_IDXS, lines[1]))
    rl = float(np.interp(lookahead, X_IDXS, lines[2]))
    le = float(np.interp(lookahead, X_IDXS, edges[0]))
    re = float(np.interp(lookahead, X_IDXS, edges[1]))
    half_width = (rl - ll) / 2 if l_prob > 0.5 and r_prob > 0.5 else self.lane_width.x / 2
    room = half_width - HALF_CAR  # left gap with the car centred

    city = float(np.interp(kph, *CITY_V))
    if city > 0.0 and l_prob > 0.5 and edge_ok[1]:
      # rightmost lane: the right kerb is less than a lane past the right line (or, with no right line, past where it would be)
      right_line = rl if r_prob > 0.5 else ll + 2 * half_width
      if re - right_line < EDGE_NO_LANE:
        return -city * float(np.clip(room - CITY_MIN_GAP, 0.0, CITY_BIAS)), 'city'

    hw = float(np.interp(kph, *HW_V))
    if hw > 0.0 and l_prob > 0.5 and edge_ok[0] and ll - le < EDGE_NO_LANE:
      # leftmost (inner) lane: the median edge is less than a lane past the left line
      return -hw * float(np.clip(room - HW_MIN_GAP, 0.0, HW_BIAS)), 'highway'
    return 0.0, ''

  def _update_bias(self, model_output: dict[str, np.ndarray], lines: np.ndarray, l_prob: float, r_prob: float,
                   lookahead: float, v_ego: float) -> None:
    want, kind = self._side_bias(model_output, lines, l_prob, r_prob, lookahead, v_ego)
    if self.going_around:
      want, kind = 0.0, ''
    step = BIAS_RATE * DT_MDL
    self.bias = float(np.clip(want, self.bias - step, self.bias + step))
    self.bias_kind = kind if kind else (self.bias_kind if abs(self.bias) > 1e-3 else '')
