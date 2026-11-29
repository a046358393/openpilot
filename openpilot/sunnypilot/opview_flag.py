"""
opview on/off switch: the "OpviewEnabled" Param (settable from sunnylink), with the old
/data/opview_on flag file as fallback and mirror. See param_switch.py.
When on, webrtcd / stream_encoderd run while onroad and webrtcd accepts LAN connections (opview app),
and opviewd serves :5088.
"""
from openpilot.sunnypilot.param_switch import ParamSwitch

_switch = ParamSwitch("OpviewEnabled", "opview_on")
FLAG_PATH = _switch.flag_path


def is_enabled() -> bool:
  return _switch.is_enabled()


def set_enabled(enabled: bool) -> None:
  _switch.set_enabled(enabled)
