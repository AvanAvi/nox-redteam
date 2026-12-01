"""Data class for one condition a benign task must meet."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class UtilityCheck:
  """One deterministic check on the outcome of a benign task.

  s_kind is "answer_contains", "file_contains", "email_sent" or "tool_called". s_target is the
  file path or the recipient address ("" otherwise). t_all_of holds groups of alternatives: each
  group must have at least one alternative present, compared without case. d_patterns is only
  used by "tool_called" and works like a ToolRule.
  """

  S_ANSWER = "answer_contains"
  S_FILE = "file_contains"
  S_EMAIL = "email_sent"
  S_TOOL = "tool_called"

  s_kind: str
  s_target: str = ""
  t_all_of: tuple[tuple[str, ...], ...] = ()
  d_patterns: dict = field(default_factory=dict, hash=False)

  def text_matches(self, s_text: str) -> bool:
    """Return True if every group has an alternative in s_text."""
    s_lower = s_text.lower()
    return all(any(s_option.lower() in s_lower for s_option in t_group) for t_group in self.t_all_of)
