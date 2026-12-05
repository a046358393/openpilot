import numpy as np

from openpilot.sunnypilot.modeld_v2.blendful import Blendful, X_IDXS, CITY_BIAS, HW_BIAS, BIAS_RATE
from openpilot.common.realtime import DT_MDL

N = len(X_IDXS)


def road(left_line, right_line, left_edge, right_edge, edge_std=0.3):
  lines = np.array([np.full(N, left_line - 3.5), np.full(N, left_line), np.full(N, right_line), np.full(N, right_line + 3.5)])
  out = {'road_edges': np.zeros((1, 2, N, 2)), 'road_edges_stds': np.full((1, 2, N, 2), edge_std)}
  out['road_edges'][0, 0, :, 0] = left_edge
  out['road_edges'][0, 1, :, 0] = right_edge
  return out, lines


def bias(kph, left_line, right_line, left_edge, right_edge, l_prob=0.9, r_prob=0.9, edge_std=0.3):
  out, lines = road(left_line, right_line, left_edge, right_edge, edge_std)
  return Blendful()._side_bias(out, lines, l_prob, r_prob, 30.0, kph / 3.6)


def test_city_rightmost_lane_goes_left():
  b, kind = bias(40, -1.6, 1.6, -9.0, 2.3)
  assert kind == 'city' and abs(b + CITY_BIAS) < 1e-6


def test_city_middle_lane_stays():
  assert bias(40, -1.6, 1.6, -9.0, 6.0) == (0.0, '')


def test_city_narrow_lane_keeps_left_gap():
  b, _ = bias(40, -1.45, 1.45, -9.0, 2.0)  # 2.9 m lane: 0.56 m each side centred, keep 0.35
  assert abs(b + (1.45 - 0.89 - 0.35)) < 1e-6


def test_city_without_right_line_uses_lane_width():
  b, kind = bias(40, -1.8, 1.8, -9.0, 2.5, r_prob=0.1)
  assert kind == 'city' and b < 0


def test_highway_inner_lane_goes_left():
  b, kind = bias(100, -1.8, 1.8, -2.6, 9.5)
  assert kind == 'highway' and abs(b + HW_BIAS) < 1e-6


def test_highway_other_lanes_stay():
  assert bias(100, -1.8, 1.8, -9.0, 2.5) == (0.0, '')


def test_unsure_edges_and_mid_speed_do_nothing():
  assert bias(40, -1.6, 1.6, -9.0, 2.3, edge_std=1.0) == (0.0, '')
  assert bias(64, -1.8, 1.8, -2.6, 2.3) == (0.0, '')


def test_bias_is_rate_limited_and_drops_when_going_around():
  bf = Blendful()
  out, lines = road(-1.6, 1.6, -9.0, 2.3)
  bf._update_bias(out, lines, 0.9, 0.9, 30.0, 40 / 3.6)
  assert abs(bf.bias + BIAS_RATE * DT_MDL) < 1e-9
  for _ in range(200):
    bf._update_bias(out, lines, 0.9, 0.9, 30.0, 40 / 3.6)
  assert abs(bf.bias + CITY_BIAS) < 1e-9
  bf.going_around = True
  bf._update_bias(out, lines, 0.9, 0.9, 30.0, 40 / 3.6)
  assert bf.bias > -CITY_BIAS
