"""
Blendful on/off switch stored as a plain file instead of a Param.

This prebuilt branch reuses tn-prebuilt's compiled libparams_c.so, whose key table
has no "Blendful" entry, so the toggle lives outside Params: the file exists = on.
"""
import os

FLAG_PATH = "/data/blendful_on" if os.path.isdir("/data") else os.path.join(os.path.expanduser("~"), ".comma", "blendful_on")


def is_enabled() -> bool:
  return os.path.exists(FLAG_PATH)


def set_enabled(enabled: bool) -> None:
  try:
    if enabled:
      os.makedirs(os.path.dirname(FLAG_PATH), exist_ok=True)
      with open(FLAG_PATH, "w") as f:
        f.write("1\n")
        f.flush()
        os.fsync(f.fileno())
    elif os.path.exists(FLAG_PATH):
      os.remove(FLAG_PATH)
  except OSError:
    pass
