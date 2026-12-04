"""
Slow for a signalled turn before the junction (driver 2026-12-05: "I know a right turn is coming, but it is too fast
to make it"; braking cancels the Toyota cruise, so the driver has no way to slow it without dropping it).

Ported and simplified from henryopen/openpilot (Custin, Taiwan) turn_slow.py + desire_helper.py's turn hold.
No lane change is held back here: this only decides whether to slow, lane changes work as before.

Is the blinker a turn or a lane change? Decided in the blinker's first LATCH_S, from junction_ahead (OSM junctions on
our road with a drivable road leaving that side) and the driver:
  - at TURN_MAX_V or over: a lane change;
  - a junction on that side TT_LO-TT_HI seconds ahead: a turn (henryopen, 21 drives, >= 25 km/h: turns caught 30 of
    50, all at the junction found; lane changes taken as turns 11 of 98);
  - SLOW_LO-SLOW_HI, the car slowed SLOWED in the first LATCH_S and a junction that side within SLOW_NEAR_M: a turn;
  - otherwise a lane change for the rest of this blinker.
A turn: slow to V_TURN by D_MARGIN short of the junction, braking only once A_START is needed, building up at ONSET_J,
at most A_MAX; easing the throttle from A_LIFT. Under V_TURN the blinker is a turn desire to the model, which plans the
corner itself. Off with the blinker, the accelerator, the junction passed, or the driver steering (for the rest of the
blinker: a lane change taken as a turn, which he is steering himself).
"""
import time

from openpilot.common.constants import CV
from openpilot.sunnypilot.mapd.junction_ahead import JunctionReader

V_TURN = 25 * CV.KPH_TO_MS        # under the lane change speed (32 km/h), so the blinker becomes a turn desire
D_MARGIN = 30.                    # m: be down to V_TURN this far before the junction (~4 s at V_TURN)
A_START = 0.3                     # m/s^2 needed before braking
A_LIFT = 0.05                     # m/s^2 needed: stop gaining speed
A_MAX = 1.5
ONSET_J = 1.5                     # m/s^3
PASSED_M = -5.
LATCH_S = 2.0
TURN_MAX_V = 60 * CV.KPH_TO_MS
TT_LO, TT_HI = 4.0, 11.0          # s ahead
SLOW_LO, SLOW_HI = 20 * CV.KPH_TO_MS, 50 * CV.KPH_TO_MS
SLOWED = 1 * CV.KPH_TO_MS
SLOW_NEAR_M = 100.


class TurnSlow:
  def __init__(self, dt: float, reader: JunctionReader | None = None):
    self.dt = dt
    self.reader = reader if reader is not None else JunctionReader()
    self.side = None          # 'L' / 'R' of the current blinker
    self.blink_t = 0.
    self.v_start = 0.
    self.kind = None          # None (deciding), 'turn', 'lane'
    self.dropped = False      # the driver steered during this blinker
    self.d = None
    self.d_t = None
    self.a_cmd = 0.
    self.a_target = 0.
    self.is_active = False

  def _stand_down(self):
    self.is_active = False
    self.a_cmd = 0.
    self.a_target = 0.

  def _new_blinker(self, side, v_ego):
    self.side, self.blink_t, self.v_start = side, 0., v_ego
    self.kind, self.dropped, self.d, self.d_t = None, False, None, None
    self._stand_down()

  def _junction(self, state, v_ego):
    """Metres to the junction on our side, carried on with the speed between file writes."""
    d_file = state.get(self.side) if state else None
    t_file = float(state.get('t', 0.)) if state else None
    if d_file is not None and t_file != self.d_t:
      self.d, self.d_t = float(d_file) - v_ego * max(time.monotonic() - t_file, 0.), t_file
    elif self.d is not None:
      self.d -= v_ego * self.dt
    return self.d

  def update(self, v_ego: float, left_blinker: bool, right_blinker: bool, override: bool, steering_pressed: bool):
    one = left_blinker != right_blinker
    if not one:
      self.side = None
      self._stand_down()
      return
    side = 'L' if left_blinker else 'R'
    if side != self.side:
      self._new_blinker(side, v_ego)
    else:
      self.blink_t += self.dt
    if steering_pressed:
      self.dropped = True

    d = self._junction(self.reader.get(), v_ego)

    if self.kind is None:
      if v_ego >= TURN_MAX_V:
        self.kind = 'lane'
      elif d is not None and v_ego * TT_LO <= d <= v_ego * TT_HI:
        self.kind = 'turn'
      elif (SLOW_LO <= v_ego <= SLOW_HI and self.v_start - v_ego >= SLOWED and d is not None and
            0. < d <= SLOW_NEAR_M):
        self.kind = 'turn'
      elif self.blink_t >= LATCH_S:
        self.kind = 'lane'

    if self.kind != 'turn' or self.dropped or override or d is None or d < PASSED_M or v_ego < V_TURN * 0.9:
      self._stand_down()
      return

    need = (v_ego ** 2 - V_TURN ** 2) / (2 * max(d - D_MARGIN, 5.))
    if need >= A_START or (self.a_cmd > 0. and need > A_LIFT):
      self.a_cmd = min(min(need, A_MAX), self.a_cmd + ONSET_J * self.dt)
      self.a_target = -self.a_cmd
      self.is_active = True
    elif need > A_LIFT:
      self.a_cmd = 0.
      self.a_target = 0.
      self.is_active = True
    else:
      self._stand_down()
