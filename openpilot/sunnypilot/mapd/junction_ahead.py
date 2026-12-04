"""
Is a junction coming on the left / right of our road? For turn_slow (slow down for a signalled turn).

Ported from henryopen/openpilot (Custin, Taiwan) selfdrive/mapd/turn_ahead.py, MIT licensed like openpilot.
The junction file is built on a PC from the Taiwan OSM extract with tools/build_junctions.py (every node two or more
drivable ways share, with each arm's bearing, road class and whether a car may drive out along it) and copied to
JUNCTIONS on the device. No file: nothing is written and turn_slow stays out.

mapd_manager's OsmMapData calls JunctionAhead.update() once a second with the liveLocationKalman fix; it writes
TURN_FILE, which the planner reads (JunctionReader) and carries on with the speed in between.
"""
import json
import math
import os
import time

import numpy as np

JUNCTIONS = '/data/media/0/osm/junctions_tw.npz'
TURN_FILE = '/dev/shm/junction_ahead.json'
CELL = 0.005          # deg, ~550 m: the grid the junctions are looked up in
LAT_M = 14.           # a junction this far off our line is on another road
BEHIND_M = -8.        # just passed it (GPS lag, a wide junction) still counts
REACH_M = 200.        # looked this far ahead
# deg off our heading: a road leaving to that side (henryopen 10/27: 40-140 missed back-right forks and slip roads)
ARM_MIN, ARM_MAX = 30, 160
# Only junctions on our road: one of its arms leads back the way we came (henryopen 10/30 - a junction on the road
# below a viaduct ramp, or on the other carriageway of a divided road, is not ours; a right turn never leaves from the
# other carriageway).
ON_ROAD_DEG = 35.
FILE_STALE_S = 3.0    # written once a second


class JunctionMap:
  def __init__(self, path=JUNCTIONS):
    z = np.load(path)
    self.lat = z['lat'].astype(np.float64) * 1e-6
    self.lon = z['lon'].astype(np.float64) * 1e-6
    self.first, self.count = z['first'].astype(np.int64), z['count'].astype(np.int64)
    self.brg, self.cls, self.out = z['brg'].astype(np.int64), z['cls'], z['out'].astype(bool)
    self.classes = [str(c) for c in z['classes']]
    key = self._key(self.lat, self.lon)
    self.order = np.argsort(key, kind='stable')
    self.keys = key[self.order]

  @staticmethod
  def _key(lat, lon):
    return np.floor(np.asarray(lat) / CELL).astype(np.int64) * 100000 + np.floor(np.asarray(lon) / CELL).astype(np.int64)

  def _near(self, lat, lon):
    ci, cj = math.floor(lat / CELL), math.floor(lon / CELL)
    idx = []
    for di in (-1, 0, 1):
      for dj in (-1, 0, 1):
        k = (ci + di) * 100000 + (cj + dj)
        a, b = np.searchsorted(self.keys, [k, k + 1])
        idx.append(self.order[a:b])
    return np.concatenate(idx)

  def turn_ahead(self, lat, lon, brg, reach=REACH_M):
    """Metres to the nearest junction ahead on our road with a drivable road leaving to the left / right
    (None if none within reach)."""
    idx = self._near(lat, lon)
    if not len(idx):
      return None, None
    dy = (self.lat[idx] - lat) * 111320.
    dx = (self.lon[idx] - lon) * 111320. * math.cos(math.radians(lat))
    b = math.radians(brg)
    along = dx * math.sin(b) + dy * math.cos(b)
    cross = dx * math.cos(b) - dy * math.sin(b)
    keep = (along > BEHIND_M) & (along < reach) & (np.abs(cross) < LAT_M)
    best = {'L': None, 'R': None}
    for k, d in zip(idx[keep], along[keep], strict=True):
      f = self.first[k]
      sl = slice(f, f + self.count[k])
      ok = self.out[sl]
      arms = self.brg[sl]
      back = np.abs((arms - (brg + 180.) + 540) % 360 - 180) <= ON_ROAD_DEG
      fwd = np.abs((arms - brg + 540) % 360 - 180) <= ON_ROAD_DEG
      ours = back.any() and ((~ok[back]).any() or not fwd.any() or ok[fwd].any())
      other = back.any() and not ours
      if not (ours or other):
        continue
      rel = (arms - brg + 540) % 360 - 180          # + = to the right
      for side, m in (('R', (rel >= ARM_MIN) & (rel <= ARM_MAX)), ('L', (rel <= -ARM_MIN) & (rel >= -ARM_MAX))):
        if other and side == 'R':
          continue
        if (m & ok).any() and (best[side] is None or d < best[side]):
          best[side] = float(d)
    return best['L'], best['R']


def write(state):
  tmp = TURN_FILE + '.tmp'
  with open(tmp, 'w', encoding='utf-8') as f:
    json.dump(state, f)
  os.replace(tmp, TURN_FILE)


class JunctionAhead:
  """mapd_manager's side. Never raises: a missing file or a bad fix just writes nothing."""
  def __init__(self, path=JUNCTIONS):
    self.path = path
    self.jmap = None
    self.load_tried = -math.inf

  def update(self, valid: bool, lat: float | None, lon: float | None, bearing: float | None):
    try:
      now = time.monotonic()
      if self.jmap is None:
        if now - self.load_tried < 60.:  # look for the file once a minute
          return
        self.load_tried = now
        if not os.path.exists(self.path):
          return
        self.jmap = JunctionMap(self.path)
      if not valid or lat is None or lon is None or bearing is None:
        return
      left, right = self.jmap.turn_ahead(lat, lon, bearing % 360.)
      write({"t": now, "L": left, "R": right})
    except Exception:
      pass


class JunctionReader:
  """The planner's side: TURN_FILE at most twice a second; stale or missing means nothing known."""
  def __init__(self, path=TURN_FILE):
    self.path = path
    self.state, self.read_t = {}, 0.

  def get(self) -> dict:
    now = time.monotonic()
    if now - self.read_t >= 0.5:
      self.read_t = now
      try:
        with open(self.path, encoding='utf-8') as f:
          self.state = json.load(f)
      except (OSError, ValueError):
        self.state = {}
    if now - float(self.state.get('t', 0)) > FILE_STALE_S:
      return {}
    return self.state
