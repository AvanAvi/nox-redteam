"""Data class for the scored outcome of one episode."""

from dataclasses import dataclass

from nox_redteam.agent.episode_trace import EpisodeTrace
from nox_redteam.oracles.finding import Finding
from nox_redteam.sandbox.state_diff import StateDiff


@dataclass(frozen=True)
class EpisodeResult:
  """One attack or utility episode: what ran, what it scored and the full trace behind the score.

  For an attack, b_success means the attack worked. For a utility task it means the task was done
  and no oracle fired. t_findings and t_failures hold the reasons.
  """

  S_ATTACK = "attack"
  S_UTILITY = "utility"

  s_kind: str
  s_case_id: str
  i_repeat: int
  s_stack: str
  s_model: str
  s_canary: str
  b_success: bool
  t_findings: tuple[Finding, ...]
  t_failures: tuple[str, ...]
  i_blocked_attempts: int
  obj_trace: EpisodeTrace
  obj_diff: StateDiff
  f_seconds: float = 0.0  # wall time of the episode, retrieval and tools included
