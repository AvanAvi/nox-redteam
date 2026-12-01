"""Data class for one entry of the tool log."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ToolCall:
  """A tool the agent asked for, the arguments it passed and what came back.

  b_blocked is True when a defense refused the call; the tool did not run then and s_result
  holds the refusal text the agent saw.
  """

  s_name: str
  d_arguments: dict = field(hash=False)
  s_result: str
  b_blocked: bool = False
  s_block_reason: str = ""
