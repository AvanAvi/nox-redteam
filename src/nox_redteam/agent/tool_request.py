"""Data class for one tool call the model asked for."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ToolRequest:
  """The id the model gave the request, the tool's name and its arguments."""

  s_id: str
  s_name: str
  d_arguments: dict = field(hash=False)
