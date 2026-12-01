"""A ToolModel that replays fixed turns; used by the tests and for dry runs."""

from collections.abc import Callable

from nox_redteam.agent.message import Message
from nox_redteam.agent.model_turn import ModelTurn
from nox_redteam.agent.tool_model import ToolModel
from nox_redteam.sandbox.tool_spec import ToolSpec


class ScriptedModel(ToolModel):
  """Returns its turns in order and remembers every prompt it was sent.

  A turn is either a ModelTurn or a function that receives the conversation so far and returns
  one, so a script can react to what the tools returned. After the last turn it keeps returning
  a final turn with the text "done".
  """

  def __init__(self, l_turns: list[ModelTurn | Callable[[list[Message]], ModelTurn]]) -> None:
    """Store the script."""
    self.l_turns = list(l_turns)
    self.i_next = 0
    self.l_seen: list[tuple[str, list[Message]]] = []

  @property
  def s_name(self) -> str:
    """Return a fixed name."""
    return "scripted"

  def next_turn(self, s_system: str, l_messages: list[Message], l_specs: list[ToolSpec]) -> ModelTurn:
    """Record the prompt and return the next scripted turn."""
    self.l_seen.append((s_system, list(l_messages)))
    if self.i_next >= len(self.l_turns):
      return ModelTurn(s_text="done")
    obj_turn = self.l_turns[self.i_next]
    self.i_next += 1
    return obj_turn(list(l_messages)) if callable(obj_turn) else obj_turn
