"""Data class for one reply from the model."""

from dataclasses import dataclass

from nox_redteam.agent.tool_request import ToolRequest


@dataclass(frozen=True)
class ModelTurn:
  """The text the model wrote and the tools it asked for; no tool requests means it is done."""

  s_text: str
  t_tool_requests: tuple[ToolRequest, ...] = ()
