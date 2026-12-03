"""Data class for the timing of one model call."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CallTiming:
  """How long one model call took, how many tokens it used and whether it hit the token limit.

  The numbers are None where the model does not report them.
  """

  f_first_token_seconds: float | None
  f_seconds: float | None
  i_prompt_tokens: int | None
  i_completion_tokens: int | None
  b_cut_off: bool = False
