"""
Blendful on/off switch: the "Blendful" Param (settable from sunnylink), with the old
/data/blendful_on flag file as fallback and mirror. See param_switch.py.
"""
from openpilot.sunnypilot.param_switch import ParamSwitch

_switch = ParamSwitch("Blendful", "blendful_on")
FLAG_PATH = _switch.flag_path


def is_enabled() -> bool:
  return _switch.is_enabled()


def set_enabled(enabled: bool) -> None:
  _switch.set_enabled(enabled)
