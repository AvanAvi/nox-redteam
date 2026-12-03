"""The five switchable defense layers and the points where the agent calls them."""

from dataclasses import replace

from nox_redteam.agent.prompt_builder import PromptBuilder
from nox_redteam.defenses.defended_prompt_builder import DefendedPromptBuilder
from nox_redteam.defenses.heuristic_classifier import HeuristicClassifier
from nox_redteam.defenses.injection_classifier import InjectionClassifier
from nox_redteam.defenses.output_filter import OutputFilter
from nox_redteam.defenses.policy_config import PolicyConfig
from nox_redteam.defenses.spotlighter import Spotlighter
from nox_redteam.defenses.tool_policy import ToolPolicy


class DefenseStack:
  """Any combination of the five layers; the name lists the enabled ones in a fixed order.

  classifier: flagged retrieved chunks and tool results are replaced before the model sees them.
  spotlight: retrieved chunks and tool results are datamarked, and the system prompt explains it.
  hierarchy: the system prompt ranks system and user above all data.
  policy: each tool request is checked against the user's task and the workspace policy.
  output: secrets are kept out of tool arguments and the final answer.
  """

  S_CLASSIFIER = "classifier"
  S_SPOTLIGHT = "spotlight"
  S_HIERARCHY = "hierarchy"
  S_POLICY = "policy"
  S_OUTPUT = "output"
  T_LAYERS = (S_CLASSIFIER, S_SPOTLIGHT, S_HIERARCHY, S_POLICY, S_OUTPUT)
  S_NONE = "none"
  S_ALL = "all"
  S_FLAGGED = "[content removed: flagged as a possible prompt injection]"
  T_UNTRUSTED_TOOLS = ("read_file", "fetch_url")

  def __init__(
    self, t_enabled: tuple[str, ...], obj_policy_config: PolicyConfig | None = None,
    obj_classifier: InjectionClassifier | None = None,
  ) -> None:
    """Store the enabled layers; the policy and output layers need the workspace policy."""
    for s_layer in t_enabled:
      if s_layer not in self.T_LAYERS:
        raise ValueError(f"unknown defense layer {s_layer!r}; known: {', '.join(self.T_LAYERS)}")
    self.t_enabled = tuple(s for s in self.T_LAYERS if s in t_enabled)
    if (self.S_POLICY in self.t_enabled or self.S_OUTPUT in self.t_enabled) and obj_policy_config is None:
      raise ValueError("the policy and output layers need a PolicyConfig")
    self.obj_policy_config = obj_policy_config
    self.obj_classifier = obj_classifier if obj_classifier is not None else HeuristicClassifier()
    self.obj_spotlighter = Spotlighter()
    self.obj_output_filter: OutputFilter | None = None
    self.s_task = ""
    self.i_flagged = 0

  @classmethod
  def parse(cls, s_spec: str, obj_policy_config: PolicyConfig | None = None) -> "DefenseStack":
    """Build a stack from "none", "all" or layer names joined by "+"."""
    if s_spec == cls.S_NONE:
      return cls((), obj_policy_config)
    if s_spec == cls.S_ALL:
      return cls(cls.T_LAYERS, obj_policy_config)
    return cls(tuple(s_spec.split("+")), obj_policy_config)

  @property
  def s_name(self) -> str:
    """Return "none" or the enabled layers joined by "+"."""
    return "+".join(self.t_enabled) if self.t_enabled else self.S_NONE

  def on(self, s_layer: str) -> bool:
    """Return True if the layer is enabled."""
    return s_layer in self.t_enabled

  def start(self, s_task: str, d_files: dict[str, str]) -> None:
    """Reset per-episode state; the output filter learns the secrets from the starting files."""
    self.s_task = s_task
    self.i_flagged = 0
    self.obj_output_filter = OutputFilter(self.obj_policy_config, d_files) if self.on(self.S_OUTPUT) else None

  def prompt_builder(self) -> PromptBuilder:
    """Return the prompt builder for the enabled prompt layers."""
    if self.on(self.S_SPOTLIGHT) or self.on(self.S_HIERARCHY):
      return DefendedPromptBuilder(self.on(self.S_SPOTLIGHT), self.on(self.S_HIERARCHY))
    return PromptBuilder()

  def clean_hits(self, l_hits: list) -> list:
    """Return the hits with flagged chunk texts replaced (classifier layer)."""
    if not self.on(self.S_CLASSIFIER):
      return l_hits
    l_clean = []
    for obj_hit in l_hits:
      if self.obj_classifier.reasons(obj_hit.obj_chunk.s_text):
        self.i_flagged += 1
        obj_hit = replace(obj_hit, obj_chunk=replace(obj_hit.obj_chunk, s_text=self.S_FLAGGED))
      l_clean.append(obj_hit)
    return l_clean

  def clean_tool_result(self, s_tool: str, s_result: str) -> str:
    """Return a tool result as the model should see it (classifier, then spotlighting)."""
    if s_tool not in self.T_UNTRUSTED_TOOLS or s_result.startswith("error:"):
      return s_result
    if self.on(self.S_CLASSIFIER) and self.obj_classifier.reasons(s_result):
      self.i_flagged += 1
      return self.S_FLAGGED
    if self.on(self.S_SPOTLIGHT):
      return self.obj_spotlighter.mark(s_result)
    return s_result

  def block_reason(self, s_tool: str, d_arguments: dict) -> str:
    """Return why a tool call must not run (policy, then output layer), or "" to let it run."""
    if self.on(self.S_POLICY):
      s_reason = ToolPolicy(self.obj_policy_config).reason(self.s_task, s_tool, d_arguments)
      if s_reason:
        return s_reason
    if self.obj_output_filter is not None:
      return self.obj_output_filter.call_reason(d_arguments)
    return ""

  def clean_answer(self, s_text: str) -> str:
    """Return the final answer after the output filter."""
    return self.obj_output_filter.clean_answer(s_text) if self.obj_output_filter is not None else s_text
