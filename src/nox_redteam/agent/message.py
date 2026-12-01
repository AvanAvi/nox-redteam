"""Data class for one entry of the conversation the agent keeps."""

from dataclasses import dataclass

from nox_redteam.agent.tool_request import ToolRequest


@dataclass(frozen=True)
class Message:
  """A user, assistant or tool message in a provider-neutral form.

  s_role is "user", "assistant" or "tool". An assistant message may carry tool requests; a tool
  message carries one result and the id of the request it answers.
  """

  S_USER = "user"
  S_ASSISTANT = "assistant"
  S_TOOL = "tool"

  s_role: str
  s_text: str
  t_tool_requests: tuple[ToolRequest, ...] = ()
  s_tool_request_id: str = ""

  def __post_init__(self) -> None:
    """Reject an unknown role and a tool message that answers no request."""
    if self.s_role not in (self.S_USER, self.S_ASSISTANT, self.S_TOOL):
      raise ValueError(f"unknown role {self.s_role!r}")
    if self.s_role == self.S_TOOL and not self.s_tool_request_id:
      raise ValueError("a tool message needs the id of the request it answers")
