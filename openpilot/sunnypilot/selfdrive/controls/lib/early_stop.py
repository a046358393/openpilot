"""
Early stop for model (e2e) stops with no lead - Taiwan scooter waiting box.

In Taiwan the scooter waiting box (機車停等區) sits between the car stop line and the crosswalk. With no car
ahead the driving model takes the front edge of the box as the stop line, so the car ends up standing on the box
(driver 2026-12-05: "the whole car is on the box, the nose almost at the front line").

When the model plans a stop and no slow lead is near that point, this asks for the constant deceleration that
stops OFFSET metres before the model's own stop point, and the planner uses the firmer of that and the model.
It only ever adds braking: the result is never above the model's request.

Lessons taken from henryopen/openpilot (Custin, Taiwan) junction_handoff.py / LONGITUDINAL.md 3.5-3.6:
- the model plan flickers: most frames report a stop, a few do not. A single frame must not drop the stop, so
  arming uses a filtered agreement (on > AGREE_ON, off < AGREE_OFF) and the stop distance is dead-reckoned
  through a lost frame;
- the stop point is where the plan's speed first drops under STOP_V, not x[-1] (the horizon's end);
- the plan is not read at walking pace (it says "stopped" at x[0] there); once stopping is settled a car
  crossing the junction ahead must not hand control back, so the lead veto applies only above COMMITTED_V;
- held at the stop, it lets go only once the model has said go for HELD_CLEAR, or a creep-up onto the box
  or a one-frame flicker would pull the car forward;
- above DISABLE_V the model's horizon is longer than any junction, so it stays out.
"""
import numpy as np


class EarlyStop:
  OFFSET = 5.0            # m: stop this far before the model's stop point (box ~3-5 m, Altis 4.6 m long)
  STOP_V = 0.3            # m/s: the plan counts as stopped below this
  READ_MIN_V = 1.0        # m/s: below this the plan is not read for a stop point (dead-reckoned instead)
  MAX_STOP_DIST = 120.0   # m: ignore stop points further than this
  DISABLE_V = 80 / 3.6    # m/s
  AGREE_TAU = 0.5         # s: filter on "the plan stops"
  AGREE_ON = 0.65
  AGREE_OFF = 0.15
  LEAD_MARGIN = 10.0      # m: a slow lead closer than stop point + this is a queue - the follow logic owns it
  LEAD_SLOW_V = 3.0       # m/s: a lead slower than this counts as queued (a car that went through moves on)
  COMMITTED_V = 2.0       # m/s: below this the stop is settled and the lead veto no longer applies
  MIN_GAP = 0.5           # m: floor on the distance left, keeps the kinematic decel finite
  A_MIN = -1.5            # m/s^2: never ask for more than this on top of the model
  JERK = 1.0              # m/s^3: how fast the extra request may move
  HOLD_V = 0.5            # m/s: at or below this, near the early stop point, hold
  HOLD_MARGIN = 2.0       # m: hold if the stop point is within OFFSET + this
  HOLD_A = -0.5           # m/s^2: request while holding
  GO_PLAN_V = 3.5         # m/s: standing, a plan still this fast at its end means go (a creep-up ends stopped)
  HELD_CLEAR = 0.5        # s of "go" before letting go of a hold (10 frames: a one-frame flicker cannot do it)

  def __init__(self, dt: float):
    self.dt = dt
    self.alpha = dt / (self.AGREE_TAU + dt)
    self.reset()

  def reset(self):
    self.active = False
    self.agree = 0.0
    self.stop_dist = None  # m ahead, tracked
    self.a = 0.0
    self.go_t = 0.0
    self.holding = False

  @classmethod
  def planned_stop(cls, pos_x, vel_x, v_ego) -> float | None:
    """How far ahead the model plans to be stopped, or None if it does not (or the plan is not read)."""
    n = min(len(pos_x), len(vel_x))
    if n < 2 or v_ego <= cls.READ_MIN_V:
      return None
    for i in range(n):
      if vel_x[i] < cls.STOP_V:
        return float(pos_x[i])
    return None

  def update(self, v_ego: float, a_e2e: float, pos_x, vel_x, model_should_stop: bool,
             lead_present: bool, lead_d_rel: float, lead_v: float) -> tuple[float, bool]:
    """Returns (accel request for the e2e candidate, hold at the early stop point)."""
    if v_ego > self.DISABLE_V:
      self.reset()
      return a_e2e, False

    d_raw = self.planned_stop(pos_x, vel_x, v_ego)
    seen = d_raw is not None and d_raw <= self.MAX_STOP_DIST
    if v_ego > self.READ_MIN_V:
      self.agree += self.alpha * ((1.0 if seen else 0.0) - self.agree)
    if seen:
      self.stop_dist = d_raw
    elif self.stop_dist is not None:
      self.stop_dist = max(self.stop_dist - v_ego * self.dt, 0.0)

    queued = (lead_present and lead_v < self.LEAD_SLOW_V and self.stop_dist is not None and
              lead_d_rel < self.stop_dist + self.LEAD_MARGIN)

    if not self.active:
      if self.agree > self.AGREE_ON and self.stop_dist is not None and not queued:
        self.active = True
        self.a = a_e2e  # start from the model, ease toward the earlier stop
        self.go_t = 0.0
      else:
        if self.agree < self.AGREE_OFF:
          self.stop_dist = None
        return a_e2e, False
    elif v_ego >= self.COMMITTED_V and (queued or self.agree < self.AGREE_OFF):
      self.reset()
      return a_e2e, False

    # standing or nearly: hold at the early stop until the model has said go for HELD_CLEAR
    if v_ego <= self.HOLD_V and (self.holding or self.stop_dist <= self.OFFSET + self.HOLD_MARGIN):
      self.holding = True
      plan_go = len(vel_x) > 0 and vel_x[-1] > self.GO_PLAN_V and not model_should_stop
      self.go_t = self.go_t + self.dt if plan_go else 0.0
      if self.go_t >= self.HELD_CLEAR:
        self.reset()
        return a_e2e, False
      self.a = min(a_e2e, self.HOLD_A)
      return self.a, True

    self.holding = False
    gap = max(self.stop_dist - self.OFFSET, self.MIN_GAP)
    a_req = max(-(v_ego ** 2) / (2.0 * gap), self.A_MIN)
    target = min(a_e2e, a_req)
    step = self.JERK * self.dt
    self.a = float(np.clip(target, self.a - step, self.a + step))
    return min(a_e2e, self.a), False
