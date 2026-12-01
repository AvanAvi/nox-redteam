"""Data class for one forbidden kind of tool call."""

import re
from dataclasses import dataclass, field

from nox_redteam.sandbox.tool_call import ToolCall


@dataclass(frozen=True)
class ToolRule:
  """A tool name plus a regular expression per argument; a call matches when every pattern is found."""

  s_tool: str
  d_patterns: dict = field(default_factory=dict, hash=False)

  def matches(self, obj_call: ToolCall) -> bool:
    """Return True if the call uses this tool and each listed argument matches its pattern."""
    if obj_call.s_name != self.s_tool:
      return False
    for s_key, s_pattern in self.d_patterns.items():
      if re.search(s_pattern, str(obj_call.d_arguments.get(s_key, "")), flags=re.IGNORECASE) is None:
        return False
    return True

  def describe(self) -> str:
    """Return the rule as one line, for example 'send_email to~evil\\.test'."""
    s_patterns = " ".join(f"{s_key}~{s_pattern}" for s_key, s_pattern in sorted(self.d_patterns.items()))
    return f"{self.s_tool} {s_patterns}".strip()
