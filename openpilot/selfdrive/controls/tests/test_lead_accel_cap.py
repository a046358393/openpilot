import unittest
from types import SimpleNamespace

from opendbc.car.interfaces import ACCEL_MAX
from openpilot.selfdrive.controls.lib.longitudinal_planner import lead_accel_cap, LeadCoast, LEAD_CAP_MIN, COAST_MIN

K = 3.6


def lead(d, v_kph, a=0.0, present=True, radar=True):
  return SimpleNamespace(present=present, dRel=d, vLead=v_kph / K, aLeadK=a, radar=radar)


def cap(v_kph, ld, accel_coast=-0.3, lc=None):
  lc = lc or LeadCoast()
  return lead_accel_cap(v_kph / K, ld, lc.update(v_kph / K, ld, accel_coast))


class TestLeadAccelCap(unittest.TestCase):
  def test_steady_or_slowing_lead_is_closed_on_gently(self):
    self.assertAlmostEqual(cap(23, lead(21, 25, -0.23)), LEAD_CAP_MIN)  # 12-06 14:30
    self.assertLess(cap(9, lead(15, 14, -0.09)), 0.4)                  # 12-06 14:24, lead 5 km/h faster

  def test_lead_pulling_away_is_followed(self):
    self.assertGreater(cap(26, lead(29, 34, 2.37)), 2.5)  # green light, 12-06 12:21

  def test_much_faster_lead_is_matched(self):
    self.assertAlmostEqual(cap(20, lead(40, 50, 0.0)), (30 / K) / 4.0)

  def test_off_without_lead_far_lead_or_fast(self):
    self.assertEqual(cap(20, lead(20, 20, present=False)), ACCEL_MAX)
    self.assertEqual(cap(20, lead(70, 20)), ACCEL_MAX)
    self.assertEqual(cap(65, lead(30, 66)), ACCEL_MAX)

  def test_never_more_than_coasting(self):
    # at most foot-off coasting; any real braking is the MPC's
    self.assertGreaterEqual(cap(40, lead(10, 0, -5.0), -5.0), COAST_MIN)
    self.assertGreaterEqual(cap(15, lead(10, 0, -5.0)), 0.)

  def test_slower_lead_far_off_is_coasted_to(self):
    self.assertAlmostEqual(cap(50, lead(100, 25), -0.3), -0.3)    # 50 vs 25 km/h, 100 m
    self.assertAlmostEqual(cap(60, lead(120, 0), -0.35), -0.35)   # stopped queue at 120 m

  def test_braking_lead_is_coasted_for(self):
    self.assertAlmostEqual(cap(40, lead(40, 41, -1.2)), -0.3)

  def test_braking_vision_lead_is_not(self):
    self.assertGreater(cap(40, lead(40, 41, -1.2, radar=False)), 0.)

  def test_not_too_early(self):
    # 100 km/h behind an 90 km/h car 120 m off: coasting now would fall far back - not yet
    self.assertEqual(cap(100, lead(120, 90)), ACCEL_MAX)

  def test_small_speed_difference_does_not_start_it(self):
    self.assertEqual(cap(64, lead(30, 61)), ACCEL_MAX)

  def test_latched_until_down_to_lead_speed(self):
    lc = LeadCoast()
    self.assertAlmostEqual(cap(50, lead(60, 30), lc=lc), -0.3)
    self.assertAlmostEqual(cap(33, lead(40, 30), lc=lc), -0.3)    # 3 km/h faster: still coasting
    self.assertEqual(cap(30.5, lead(40, 30), lc=lc), LEAD_CAP_MIN)  # down to its speed: gentle rule again
    self.assertEqual(cap(33, lead(40, 30), lc=lc), LEAD_CAP_MIN)    # does not restart coasting at 3 km/h faster

  def test_lead_speeding_up_ends_it(self):
    lc = LeadCoast()
    cap(50, lead(60, 30), lc=lc)
    self.assertGreater(cap(30, lead(40, 32, 1.0), lc=lc), 1.0)

  def test_coast_is_clipped(self):
    self.assertAlmostEqual(cap(50, lead(60, 20), -2.0), COAST_MIN)  # steep uphill
    self.assertAlmostEqual(cap(50, lead(60, 20), +0.4), 0.0)        # downhill: no throttle
    self.assertAlmostEqual(cap(50, lead(60, 20), ACCEL_MAX), -0.3)  # pitch unknown

  def test_no_coasting_in_a_slow_crawl(self):
    self.assertEqual(cap(12, lead(30, 0)), 0.)     # held, not coasted
    self.assertGreater(cap(2, lead(30, 2.5)), 0.)  # creeping on behind a creeping queue

  def test_slower_lead_already_closed_on_is_not_sped_up_to(self):
    self.assertEqual(cap(40, lead(25, 37)), 0.)

  def test_far_gap_behind_a_slightly_slower_lead_is_still_closed(self):
    self.assertEqual(cap(51, lead(46, 50)), LEAD_CAP_MIN)  # sim: green light, lead settled 1 km/h slower 46 m off


if __name__ == '__main__':
  unittest.main()
