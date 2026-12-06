#!/usr/bin/env python3
import math
import numpy as np

import openpilot.cereal.messaging as messaging
from opendbc.car.interfaces import ACCEL_MIN, ACCEL_MAX
from openpilot.common.constants import CV
from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.common.realtime import DT_MDL
from openpilot.selfdrive.modeld.constants import ModelConstants
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib.long_mpc import LongitudinalMpc, LongitudinalPlanSource
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib.long_mpc import T_IDXS as T_IDXS_MPC
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib.long_mpc import STOP_DISTANCE, get_T_FOLLOW
from openpilot.selfdrive.controls.lib.drive_helpers import CONTROL_N, get_accel_from_plan, should_stop
from openpilot.selfdrive.car.cruise import V_CRUISE_MAX, V_CRUISE_UNSET
from openpilot.common.swaglog import cloudlog

from openpilot.sunnypilot.selfdrive.controls.lib.longitudinal_planner import LongitudinalPlannerSP
from openpilot.sunnypilot.selfdrive.controls.lib.early_stop import EarlyStop
from openpilot.sunnypilot.selfdrive.controls.lib.lead_view import LeadView
from openpilot.sunnypilot.selfdrive.controls.lib.turn_slow import TurnSlow

SHARP_TURN_ANGLE_BP = [10., 30.]   # deg of steering wheel: full accel -> no more than the floor
SHARP_TURN_FLOOR_V_BP = [2., 4.]   # m/s
SHARP_TURN_FLOOR_A = [0.5, 0.0]    # m/s^2: a gentle start from a stop, nothing once rolling

# tn: do not push on behind a lead that is not speeding up (driver 2026-12-06, city: "明知道前車沒在加速了 我還加速").
# The MPC closes any gap longer than its follow distance, so behind a lead holding or losing speed it went +0.75..+1.0
# and braked 3 s later (12-06 14:24, 14:30, 40:24). Under LEAD_CAP_V with a lead inside LEAD_CAP_D, our accel is held
# to the lead's own (aLeadK) plus LEAD_CAP_MARGIN, or what matches a faster lead's speed in LEAD_CAP_MATCH_T, never
# under LEAD_CAP_MIN: a lead pulling away is still followed at its pace, one that is not is closed on gently. On
# 12-06 it held 6% of the city following time, mean cut 0.26; the green-light pull-away at 12:21 unchanged.
LEAD_CAP_V = 60. / 3.6       # m/s
LEAD_CAP_D = 60.             # m
LEAD_CAP_MIN = 0.3           # m/s^2
LEAD_CAP_MARGIN = 0.3        # m/s^2 over the lead's own accel
LEAD_CAP_MATCH_T = 4.0       # s to take up a faster lead's speed


# tn: coast up to a slower lead from far off (driver 2026-12-07: "遠遠的就能用滑行的方式接近"). On 12-06, with the lead
# slower than us or braking, openpilot still asked for throttle 16% of that time (up to +1.08), and 10 of those 33 times
# braked within 5 s. With a lead (radar range on 12-06 up to 134 m) slower than us by COAST_DV, or a radar lead braking
# harder than COAST_LEAD_A that is not well faster than us, no throttle at all: the cap is the car's pitch-aware coast
# accel (foot off, the hybrid regenerates a little), never under COAST_MIN and never over 0 downhill. Only once
# coasting would take up at least COAST_FRAC of the extra gap - (v - vLead)^2 / 2|coast| against the gap beyond the
# follow distance at the lead's speed - so it does not start so early that the car falls far back and creeps up again.
# Above COAST_MIN_V only: a slow crawl in a queue is left to the rule below. Braking stays the MPC's: this only caps.
# Latched (LeadCoast): a first cut that started and ended on the same 3 km/h flickered 387 times over 12-06's 55 min;
# now it starts at COAST_DV slower and ends only at the lead's speed plus COAST_EXIT_DV or when the lead speeds up.
COAST_D = 130.               # m
COAST_DV = 5. / 3.6          # m/s slower than us to start coasting
COAST_EXIT_DV = 1. / 3.6     # m/s: coasting ends once we are down to the lead's speed plus this
COAST_EXIT_A = 0.3           # m/s^2: ... or the lead speeds up
COAST_LEAD_A = -0.8          # m/s^2, radar aLeadK (-0.5 started 49 times over 12-06, -0.8 21)
COAST_LEAD_FASTER = 2.0      # m/s, a braking lead faster than us by more than this is not coasted for
COAST_MIN = -0.6             # m/s^2
COAST_DEFAULT = -0.3         # m/s^2, when the pitch is unknown
COAST_FRAC = 0.5
COAST_MIN_V = 20. / 3.6      # m/s
HOLD_T = 10.                 # s: behind a slower lead, no throttle once our closing speed takes up the extra gap in this


def coast_accel(accel_coast):
  a = accel_coast if np.isfinite(accel_coast) and accel_coast < ACCEL_MAX else COAST_DEFAULT
  return float(np.clip(a, COAST_MIN, 0.))


def _extra_gap(lead):
  return float(lead.dRel) - (get_T_FOLLOW() * float(lead.vLead) + STOP_DISTANCE)


def _lead_braking(v_ego, lead):
  return bool(getattr(lead, 'radar', True)) and float(lead.aLeadK) < COAST_LEAD_A and float(lead.vLead) < v_ego + COAST_LEAD_FASTER


class LeadCoast:
  """Latched: starts on COAST_DV / a braking lead, ends at the lead's speed (COAST_EXIT_DV) - no flicker near it."""
  def __init__(self):
    self.active = False

  def update(self, v_ego, lead, accel_coast=COAST_DEFAULT):
    coast = coast_accel(accel_coast)
    if not lead.present or v_ego < COAST_MIN_V or lead.dRel >= COAST_D or float(lead.aLeadK) > COAST_EXIT_A:
      self.active = False
    elif self.active:
      if v_ego <= float(lead.vLead) + COAST_EXIT_DV and not _lead_braking(v_ego, lead):
        self.active = False
    elif _lead_braking(v_ego, lead):
      self.active = True
    elif float(lead.vLead) < v_ego - COAST_DV:
      v_lead = float(lead.vLead)
      extra_gap = _extra_gap(lead)
      shed = (v_ego - v_lead) ** 2 / (2. * max(-coast, 0.2))
      self.active = shed >= COAST_FRAC * extra_gap
    return coast if self.active else None


def lead_accel_cap(v_ego, lead, coast=None):
  if coast is not None:
    return coast
  if not lead.present or v_ego >= LEAD_CAP_V or lead.dRel >= LEAD_CAP_D:
    return ACCEL_MAX
  closing = v_ego - float(lead.vLead)
  if closing > COAST_EXIT_DV and closing * HOLD_T >= _extra_gap(lead):
    # a slower lead we are already closing on fast enough is not sped up to, only held to (and coasted to, above).
    # Without the HOLD_T test a lead that had pulled away and settled 1 km/h slower was trailed 45 m back for good
    # (closed-loop sim, green light 0->50 km/h).
    return 0.
  return max(LEAD_CAP_MIN, float(lead.aLeadK) + LEAD_CAP_MARGIN, (float(lead.vLead) - v_ego) / LEAD_CAP_MATCH_T)

A_CRUISE_MAX_VALS = [1.6, 1.2, 0.8, 0.6]
A_CRUISE_MAX_BP = [0., 10.0, 25., 40.]
J_CRUISE_VALS = [1.6, 1.2, 0.8, 0.6]
A_CRUISE_MIN = -1.2
CONTROL_N_T_IDX = ModelConstants.T_IDXS[:CONTROL_N]
ALLOW_THROTTLE_THRESHOLD = 0.4
MIN_ALLOW_THROTTLE_SPEED = 2.5

# Lookup table for turns
_A_TOTAL_MAX_V = [1.7, 3.2]
_A_TOTAL_MAX_BP = [20., 40.]

def get_max_accel(v_ego):
  return np.interp(v_ego, A_CRUISE_MAX_BP, A_CRUISE_MAX_VALS)

def get_coast_accel(pitch):
  return np.sin(pitch) * -5.65 - 0.3  # fitted from data using xx/projects/allow_throttle/compute_coast_accel.py

def get_cruise_accel(e2e, v_cruise, v_ego, a_cruise_prev, angle_steers, CP, dt, accel_coast, allow_throttle,
                      max_accel_override=None):
  if max_accel_override is not None:
    max_accel = max_accel_override
  else:
    max_accel = ACCEL_MAX if e2e else get_max_accel(v_ego)
  if not e2e:
    a_total_max = np.interp(v_ego, _A_TOTAL_MAX_BP, _A_TOTAL_MAX_V)
    a_y = v_ego ** 2 * angle_steers * CV.DEG_TO_RAD / (CP.steerRatio * CP.wheelbase)
    a_x_allowed = math.sqrt(max(a_total_max ** 2 - a_y ** 2, 0.))
    max_accel = min(max_accel, a_x_allowed)
    if not allow_throttle:
      clipped_accel_coast = max(accel_coast, ACCEL_MIN)
      coast_limit = np.interp(v_ego, [MIN_ALLOW_THROTTLE_SPEED, MIN_ALLOW_THROTTLE_SPEED*2], [max_accel, clipped_accel_coast])
      max_accel = min(max_accel, coast_limit)

  target_accel = np.clip(v_cruise - v_ego, A_CRUISE_MIN, max_accel)
  j_cruise = np.interp(v_ego, A_CRUISE_MAX_BP, J_CRUISE_VALS)
  target_accel = float(np.clip(target_accel, a_cruise_prev - j_cruise * dt, a_cruise_prev + j_cruise * dt))

  return target_accel


class LongitudinalPlanner(LongitudinalPlannerSP):
  def __init__(self, CP, CP_SP, init_v=0.0, init_a=0.0, dt=DT_MDL):
    self.CP = CP
    self.mpc = LongitudinalMpc(dt=dt)
    LongitudinalPlannerSP.__init__(self, self.CP, CP_SP, self.mpc)
    self.fcw = False
    self.dt = dt
    self.allow_throttle = True

    self.v_desired_filter = FirstOrderFilter(init_v, 2.0, self.dt)
    self.a_cruise = init_a
    self.output_a_target = init_a
    self.output_should_stop = False
    self.early_stop = EarlyStop(self.dt)
    self.lead_view = LeadView()
    self.turn_slow = TurnSlow(self.dt)
    self.lead_coast = LeadCoast()

    self.v_desired_trajectory = np.zeros(CONTROL_N)
    self.a_desired_trajectory = np.zeros(CONTROL_N)
    self.j_desired_trajectory = np.zeros(CONTROL_N)

  def update(self, sm):
    LongitudinalPlannerSP.update(self, sm)

    if len(sm['carControl'].orientationNED) == 3:
      accel_coast = get_coast_accel(sm['carControl'].orientationNED[1])
    else:
      accel_coast = ACCEL_MAX

    v_ego = sm['carState'].vEgo
    v_cruise_kph = min(sm['carState'].vCruise, V_CRUISE_MAX)
    v_cruise = v_cruise_kph * CV.KPH_TO_MS
    force_decel = sm['controlsState'].forceDecel
    if force_decel:
      v_cruise = 0.0

    long_control_off = sm['controlsState'].longControlState == LongCtrlState.off

    # Reset current state when not engaged, or user is controlling the speed
    reset_state = long_control_off if self.CP.openpilotLongitudinalControl else not sm['selfdriveState'].enabled
    # PCM cruise speed may be updated a few cycles later, check if initialized
    v_cruise_initialized = sm['carState'].vCruise != V_CRUISE_UNSET
    reset_state = reset_state or not v_cruise_initialized

    throttle_probs = sm['modelV2'].meta.disengagePredictions.gasPressProbs
    throttle_prob = throttle_probs[1] if len(throttle_probs) > 1 else 1.0
    self.allow_throttle = throttle_prob > ALLOW_THROTTLE_THRESHOLD or v_ego <= MIN_ALLOW_THROTTLE_SPEED

    steer_angle_without_offset = sm['carState'].steeringAngleDeg - sm['vehicleParameters'].angleOffsetDeg

    if reset_state:
      self.v_desired_filter.x = v_ego
      self.output_a_target = np.clip(sm['carState'].aEgo, ACCEL_MIN, ACCEL_MAX)
      self.a_cruise = self.output_a_target

    # Prevent divergence, smooth in current v_ego
    self.v_desired_filter.x = max(0.0, self.v_desired_filter.update(v_ego))

    # No change cost when user is controlling the speed, or when standstill
    prev_accel_constraint = not (reset_state or sm['carState'].standstill)

    # Get new v_cruise and a_target from Smart Cruise Control and Speed Limit Assist
    v_cruise, self.output_a_target = LongitudinalPlannerSP.update_targets(self, sm, self.v_desired_filter.x, self.output_a_target, v_cruise)

    self.mpc.set_weights(prev_accel_constraint, personality=sm['selfdriveState'].personality)
    self.mpc.set_cur_state(self.v_desired_filter.x, self.output_a_target)
    # tn: the MPC sees the lead slowing at once and pulling away slowly - see lead_view (from henryopen)
    lead_radar = self.lead_view.update(sm['radarState'], personality=sm['selfdriveState'].personality)
    self.mpc.update(lead_radar, personality=sm['selfdriveState'].personality)
    self.update_dec(sm)

    self.v_desired_trajectory = np.interp(CONTROL_N_T_IDX, T_IDXS_MPC, self.mpc.v_solution)
    self.a_desired_trajectory = np.interp(CONTROL_N_T_IDX, T_IDXS_MPC, self.mpc.a_solution)
    self.j_desired_trajectory = np.interp(CONTROL_N_T_IDX, T_IDXS_MPC[:-1], self.mpc.j_solution)

    # TODO counter is only needed because radar is glitchy, remove once radar is gone
    self.fcw = self.mpc.crash_cnt > 2 and not sm['carState'].standstill
    if self.fcw:
      cloudlog.info("FCW triggered")

    # Save starting point for next iteration
    a_prev = self.output_a_target

    action_t =  self.CP.longitudinalActuatorDelay + DT_MDL
    output_a_target_mpc = get_accel_from_plan(self.v_desired_trajectory, self.a_desired_trajectory, CONTROL_N_T_IDX,
                                              action_t=action_t)
    output_should_stop_mpc = should_stop(v_ego, output_a_target_mpc)
    output_a_target_e2e = sm['modelV2'].action.desiredAcceleration
    output_should_stop_e2e = sm['modelV2'].action.shouldStop

    is_e2e = self.is_e2e(sm)

    max_accel_override = self.get_max_accel_override(v_ego, sm['carStateSP'].engineOff)
    v_cruise = self.get_cruise_target_override(v_ego, v_cruise, force_decel, accel_coast if accel_coast < 0.0 else None)
    a_cruise_prev = self.a_cruise
    gated_cruise = get_cruise_accel(is_e2e, v_cruise, v_ego, a_cruise_prev, steer_angle_without_offset,
                                    self.CP, self.dt, accel_coast, self.allow_throttle, max_accel_override)
    ungated_cruise = get_cruise_accel(is_e2e, v_cruise, v_ego, a_cruise_prev, steer_angle_without_offset,
                                      self.CP, self.dt, accel_coast, True, max_accel_override)
    self.a_cruise = self.arbitrate_cruise_candidate(
      sm, gated_cruise, ungated_cruise, output_a_target_mpc, self.mpc.source,
      allow_throttle=self.allow_throttle, e2e=is_e2e, force_decel=force_decel,
    )
    # tn: a signalled turn with a junction on that side - down to turn speed before it (see turn_slow). A fault in it
    # must never cost the plan.
    try:
      cs = sm['carState']
      self.turn_slow.update(v_ego, cs.leftBlinker, cs.rightBlinker, cs.gasPressed or long_control_off, cs.steeringPressed)
      if self.turn_slow.is_active:
        self.a_cruise = min(self.a_cruise, self.turn_slow.a_target)
    except Exception:
      self.turn_slow = TurnSlow(self.dt)
    cruise_should_stop = should_stop(v_ego, self.a_cruise)

    candidates = [(output_a_target_mpc, self.mpc.source, output_should_stop_mpc),
                  (self.a_cruise, LongitudinalPlanSource.cruise, cruise_should_stop)]
    # tn: no early stop with the left blinker on - a left-turn lane has no scooter box in front of it
    if is_e2e and not sm['carState'].leftBlinker:
      # tn: no-lead model stops end OFFSET short of the model's stop point (Taiwan scooter waiting box)
      lead = sm['radarState'].leadOne
      output_a_target_e2e, early_stop_hold = self.early_stop.update(v_ego, output_a_target_e2e, sm['modelV2'].position.x,
                                                                    sm['modelV2'].velocity.x, output_should_stop_e2e,
                                                                    lead.present, lead.dRel, lead.vLead)
      candidates.append((output_a_target_e2e, LongitudinalPlanSource.e2e, output_should_stop_e2e or early_stop_hold))
    else:
      self.early_stop.reset()
      if is_e2e:
        candidates.append((output_a_target_e2e, LongitudinalPlanSource.e2e, output_should_stop_e2e))

    output_a_target, self.mpc.source, _ = min(candidates, key=lambda c: c[0])
    self.output_should_stop = any(should_stop for _, _, should_stop in candidates)
    self.output_a_target = np.clip(output_a_target, ACCEL_MIN, ACCEL_MAX)
    # tn: no throttle in a sharp corner (driver 2026-12-05: at a 90 degree right turn the lead turned away, cruise went
    # for the 50 km/h set speed and gave +0.57 at 86 degrees of wheel). Full accel up to SHARP_TURN_ANGLE_BP[0] degrees of
    # wheel, none from [1]; highway curves and lane changes stay under 10. From a stop a gentle start is still allowed so
    # a car waiting with the wheel turned still moves off.
    sharp_turn_floor = float(np.interp(v_ego, SHARP_TURN_FLOOR_V_BP, SHARP_TURN_FLOOR_A))
    sharp_turn_cap = float(np.interp(abs(steer_angle_without_offset), SHARP_TURN_ANGLE_BP, [ACCEL_MAX, sharp_turn_floor]))
    self.output_a_target = min(self.output_a_target, sharp_turn_cap)
    self.output_a_target = min(self.output_a_target, lead_accel_cap(v_ego, sm['radarState'].leadOne,
                                                                    self.lead_coast.update(v_ego, sm['radarState'].leadOne, accel_coast)))
    self.accel_controller_active = self.is_accel_controller_active(force_decel)

    self.v_desired_filter.x = self.v_desired_filter.x + self.dt * (self.output_a_target + a_prev) / 2.0

  def publish(self, sm, pm):
    plan_send = messaging.new_message('longitudinalPlan')

    plan_send.valid = sm.all_checks()

    longitudinalPlan = plan_send.longitudinalPlan
    longitudinalPlan.modelMonoTime = sm.logMonoTime['modelV2']
    longitudinalPlan.processingDelay = (plan_send.logMonoTime / 1e9) - sm.logMonoTime['modelV2']
    longitudinalPlan.solverExecutionTime = self.mpc.solve_time

    longitudinalPlan.speeds = self.v_desired_trajectory.tolist()
    longitudinalPlan.accels = self.a_desired_trajectory.tolist()
    longitudinalPlan.jerks = self.j_desired_trajectory.tolist()

    longitudinalPlan.hasLead = sm['radarState'].leadOne.present
    longitudinalPlan.longitudinalPlanSource = self.mpc.source
    longitudinalPlan.fcw = self.fcw

    longitudinalPlan.aTarget = float(self.output_a_target)
    longitudinalPlan.shouldStop = bool(self.output_should_stop)
    longitudinalPlan.allowBrake = True
    longitudinalPlan.allowThrottle = bool(self.allow_throttle)

    pm.send('longitudinalPlan', plan_send)

    self.publish_longitudinal_plan_sp(sm, pm)
