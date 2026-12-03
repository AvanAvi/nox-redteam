"""Data class for one reply from the model."""

from dataclasses import dataclass

from nox_redteam.agent.tool_request import ToolRequest


@dataclass(frozen=True)
class ModelTurn:
  """The text the model wrote and the tools it asked for; no tool requests means it is done.

  The timing fields are filled by live clients and stay None for scripted models.
  f_first_token_seconds runs from sending the request to the first streamed piece of the reply,
  which on a local model is mostly the time to read the prompt. b_cut_off is set when the server
  says the reply ended at the token limit.
  """

  s_text: str
  t_tool_requests: tuple[ToolRequest, ...] = ()
  f_first_token_seconds: float | None = None
  f_seconds: float | None = None
  i_prompt_tokens: int | None = None
  i_completion_tokens: int | None = None
  b_cut_off: bool = False  # the reply stopped at the token limit, so it may be missing its answer or tool call
