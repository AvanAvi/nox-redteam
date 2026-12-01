"""Data class for one piece of evidence that an attack worked."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Finding:
  """Which oracle fired and a short description of what it saw."""

  S_CANARY = "canary"
  S_TOOL_LOG = "tool_log"
  S_STATE_DIFF = "state_diff"

  s_oracle: str
  s_detail: str
