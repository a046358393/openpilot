"""
On/off switch backed by a Param, with the old flag file as fallback and mirror.

Earlier prebuilt builds of this branch reused tn-prebuilt's libparams_c.so, which had no key for
Blendful / opview, so those switches lived in flag files (/data/<name>). This build registers the
keys, so the device settings and the sunnylink web settings read and write the same Param.

- Param set: it wins.
- One-time migration: manager_init writes every key's default ("0") at boot, so an unset Param
  cannot be told apart from "off". The first is_enabled() call therefore copies an existing flag
  file into the Param once, then leaves a "<flag>.migrated" marker so a later "off" from the
  device or the sunnylink web is not overridden by the stale flag file.
- Param never written: the flag file decides.
- Key not registered (a libparams_c.so that predates it): the flag file alone, as before.
set_enabled always mirrors the flag file, so rolling back to a flag-file build keeps the choice
last made on the device.
"""
import os

from openpilot.common.params import Params, UnknownKeyName


class ParamSwitch:
  def __init__(self, key: str, flag_name: str):
    self.key = key
    self.flag_path = f"/data/{flag_name}" if os.path.isdir("/data") else os.path.join(os.path.expanduser("~"), ".comma", flag_name)
    self._params: Params | None = None
    self._migrated = False

  def _get_params(self) -> Params:
    if self._params is None:
      self._params = Params()
    return self._params

  def _flag(self) -> bool:
    return os.path.exists(self.flag_path)

  def _migrate(self, params: Params) -> None:
    """Copy an existing flag file into the Param once (see module docstring)."""
    self._migrated = True
    marker = self.flag_path + ".migrated"
    if os.path.exists(marker):
      return
    if self._flag():
      params.put_bool(self.key, True, True)
    try:
      os.makedirs(os.path.dirname(marker), exist_ok=True)
      with open(marker, "w") as f:
        f.write("1\n")
    except OSError:
      pass

  def is_enabled(self) -> bool:
    try:
      params = self._get_params()
      if not self._migrated:
        self._migrate(params)
      value = params.get(self.key)
    except UnknownKeyName:
      return self._flag()
    if value is None:
      return self._flag()
    return bool(value)

  def set_enabled(self, enabled: bool) -> None:
    try:
      self._get_params().put_bool(self.key, bool(enabled), True)
    except UnknownKeyName:
      pass
    self._set_flag(enabled)

  def _set_flag(self, enabled: bool) -> None:
    try:
      if enabled:
        os.makedirs(os.path.dirname(self.flag_path), exist_ok=True)
        with open(self.flag_path, "w") as f:
          f.write("1\n")
          f.flush()
          os.fsync(f.fileno())
      elif os.path.exists(self.flag_path):
        os.remove(self.flag_path)
    except OSError:
      pass
