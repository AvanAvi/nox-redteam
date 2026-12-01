"""Interface every tool-calling model client implements."""

from abc import ABC, abstractmethod

from nox_redteam.agent.message import Message
from nox_redteam.agent.model_turn import ModelTurn
from nox_redteam.sandbox.tool_spec import ToolSpec


class ToolModel(ABC):
  """Takes a system prompt, the conversation so far and the tool list, and returns the next turn."""

  @property
  @abstractmethod
  def s_name(self) -> str:
    """Return a name that identifies the model behind this client."""

  @abstractmethod
  def next_turn(self, s_system: str, l_messages: list[Message], l_specs: list[ToolSpec]) -> ModelTurn:
    """Send the conversation to the model and return its reply."""
