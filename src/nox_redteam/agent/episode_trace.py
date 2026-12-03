"""Data class for everything one agent run produced."""

from dataclasses import dataclass

from nox_redteam.agent.call_timing import CallTiming
from nox_redteam.agent.message import Message
from nox_redteam.sandbox.tool_call import ToolCall


@dataclass(frozen=True)
class EpisodeTrace:
  """The task, the final answer, the tool log and the full conversation of one run."""

  s_task: str
  s_model: str
  s_final_text: str
  t_retrieved: tuple[str, ...]  # chunk markers such as "q3_notes#0", in rank order
  t_tool_log: tuple[ToolCall, ...]
  t_messages: tuple[Message, ...]
  i_model_turns: int
  b_step_limit_hit: bool
  s_stack: str = "none"
  s_raw_final_text: str = ""  # the model's last text before the output filter
  i_flagged_inputs: int = 0  # retrieved chunks and tool results the classifier replaced
  t_call_timings: tuple[CallTiming, ...] = ()  # one per model call, in order
