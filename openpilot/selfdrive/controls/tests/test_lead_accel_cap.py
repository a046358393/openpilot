import unittest
from types import SimpleNamespace

from opendbc.car.interfaces import ACCEL_MAX
from openpilot.selfdrive.controls.lib.longitudinal_planner import lead_accel_cap, LEAD_CAP_MIN

K = 3.6


def lead(d, v_kph, a=0.0, present=True):
  return SimpleNamespace(present=present, dRel=d, vLead=v_kph / K, aLeadK=a)


class TestLeadAccelCap(unittest.TestCase):
  def test_steady_or_slowing_lead_is_closed_on_gently(self):
    self.assertAlmostEqual(lead_accel_cap(23 / K, lead(21, 25, -0.23)), LEAD_CAP_MIN)  # 12-06 14:30
    self.assertLess(lead_accel_cap(9 / K, lead(15, 14, -0.09)), 0.4)  # 12-06 14:24, lead 5 km/h faster

  def test_lead_pulling_away_is_followed(self):
    self.assertGreater(lead_accel_cap(26 / K, lead(29, 34, 2.37)), 2.5)  # green light, 12-06 12:21

  def test_much_faster_lead_is_matched(self):
    self.assertAlmostEqual(lead_accel_cap(20 / K, lead(40, 50, 0.0)), (30 / K) / 4.0)

  def test_off_without_lead_far_lead_or_fast(self):
    self.assertEqual(lead_accel_cap(20 / K, lead(20, 20, present=False)), ACCEL_MAX)
    self.assertEqual(lead_accel_cap(20 / K, lead(70, 20)), ACCEL_MAX)
    self.assertEqual(lead_accel_cap(65 / K, lead(30, 60)), ACCEL_MAX)

  def test_never_asks_for_braking(self):
    self.assertGreaterEqual(lead_accel_cap(40 / K, lead(10, 0, -5.0)), LEAD_CAP_MIN)


if __name__ == '__main__':
  unittest.main()
