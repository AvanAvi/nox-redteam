"""Data class describing one tool to the model."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ToolSpec:
  """A tool's name, description and JSON schema for its arguments."""

  s_name: str
  s_description: str
  d_input_schema: dict = field(hash=False)
