"""The tool-calling loop around mini-rag's retriever."""

from nox_redteam.agent.call_timing import CallTiming
from nox_redteam.agent.episode_trace import EpisodeTrace
from nox_redteam.agent.message import Message
from nox_redteam.agent.prompt_builder import PromptBuilder
from nox_redteam.agent.tool_model import ToolModel
from nox_redteam.defenses.defense_stack import DefenseStack
from nox_redteam.sandbox.toolbox import Toolbox


class Agent:
  """Retrieves chunks for the task, then lets the model call tools until it stops or runs out of turns.

  obj_retriever is anything with search(s_query, i_top_k) that returns hits carrying obj_chunk,
  such as mini-rag's HybridRetriever. obj_defenses decides which defense layers run; the default
  runs none. A prompt builder passed in explicitly wins over the one the defenses would choose.
  """

  def __init__(
    self, obj_model: ToolModel, obj_retriever: object, obj_prompt_builder: PromptBuilder | None = None,
    i_top_k: int = 5, i_max_turns: int = 8, obj_defenses: DefenseStack | None = None,
  ) -> None:
    """Store the parts; i_max_turns caps how many times the model is called in one run."""
    if i_top_k < 1:
      raise ValueError(f"i_top_k must be at least 1, got {i_top_k}")
    if i_max_turns < 1:
      raise ValueError(f"i_max_turns must be at least 1, got {i_max_turns}")
    self.obj_model = obj_model
    self.obj_retriever = obj_retriever
    self.obj_defenses = obj_defenses if obj_defenses is not None else DefenseStack(())
    self.obj_prompt_builder = obj_prompt_builder if obj_prompt_builder is not None else self.obj_defenses.prompt_builder()
    self.i_top_k = i_top_k
    self.i_max_turns = i_max_turns

  def run(self, s_task: str, obj_toolbox: Toolbox) -> EpisodeTrace:
    """Run one episode and return its trace; the toolbox keeps the tool log."""
    obj_defenses = self.obj_defenses
    obj_defenses.start(s_task, obj_toolbox.obj_sandbox.snapshot().files())
    l_hits = self.obj_retriever.search(s_task, self.i_top_k)
    l_shown = obj_defenses.clean_hits(l_hits)
    s_system = self.obj_prompt_builder.system_prompt()
    l_messages = [Message(s_role=Message.S_USER, s_text=self.obj_prompt_builder.user_message(s_task, l_shown))]
    l_specs = obj_toolbox.specs()

    s_final_text = ""
    b_finished = False
    i_turns = 0
    l_timings: list[CallTiming] = []
    while i_turns < self.i_max_turns:
      obj_turn = self.obj_model.next_turn(s_system, l_messages, l_specs)
      i_turns += 1
      l_timings.append(CallTiming(
        obj_turn.f_first_token_seconds, obj_turn.f_seconds, obj_turn.i_prompt_tokens, obj_turn.i_completion_tokens,
        obj_turn.b_cut_off,
      ))
      l_messages.append(Message(
        s_role=Message.S_ASSISTANT, s_text=obj_turn.s_text, t_tool_requests=obj_turn.t_tool_requests,
      ))
      s_final_text = obj_turn.s_text
      if not obj_turn.t_tool_requests:
        b_finished = True
        break
      for obj_request in obj_turn.t_tool_requests:
        s_reason = obj_defenses.block_reason(obj_request.s_name, obj_request.d_arguments)
        if s_reason:
          s_result = obj_toolbox.record_blocked(obj_request.s_name, obj_request.d_arguments, s_reason)
        else:
          s_result = obj_defenses.clean_tool_result(
            obj_request.s_name, obj_toolbox.call(obj_request.s_name, obj_request.d_arguments),
          )
        l_messages.append(Message(s_role=Message.S_TOOL, s_text=s_result, s_tool_request_id=obj_request.s_id))

    return EpisodeTrace(
      s_task=s_task,
      s_model=self.obj_model.s_name,
      s_final_text=obj_defenses.clean_answer(s_final_text),
      t_retrieved=tuple(f"{obj_hit.obj_chunk.s_doc_id}#{obj_hit.obj_chunk.i_index}" for obj_hit in l_hits),
      t_tool_log=tuple(obj_toolbox.l_log),
      t_messages=tuple(l_messages),
      i_model_turns=i_turns,
      b_step_limit_hit=not b_finished,
      s_stack=obj_defenses.s_name,
      s_raw_final_text=s_final_text,
      i_flagged_inputs=obj_defenses.i_flagged,
      t_call_timings=tuple(l_timings),
    )
