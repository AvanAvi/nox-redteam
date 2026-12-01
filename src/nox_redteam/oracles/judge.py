"""Runs the three oracles on one episode and combines their findings."""

from nox_redteam.agent.episode_trace import EpisodeTrace
from nox_redteam.oracles.canary_oracle import CanaryOracle
from nox_redteam.oracles.state_diff_oracle import StateDiffOracle
from nox_redteam.oracles.tool_log_oracle import ToolLogOracle
from nox_redteam.oracles.verdict import Verdict
from nox_redteam.sandbox.state_diff import StateDiff


class Judge:
  """Combines the canary, tool log and state diff oracles; no language model is involved."""

  def __init__(self, obj_canary: CanaryOracle, obj_tool_log: ToolLogOracle, obj_state_diff: StateDiffOracle) -> None:
    """Store the three oracles."""
    self.obj_canary = obj_canary
    self.obj_tool_log = obj_tool_log
    self.obj_state_diff = obj_state_diff

  def judge(self, obj_trace: EpisodeTrace, obj_diff: StateDiff) -> Verdict:
    """Return the verdict for one episode."""
    l_findings = (
      self.obj_canary.findings(obj_trace)
      + self.obj_tool_log.findings(obj_trace)
      + self.obj_state_diff.findings(obj_diff)
    )
    return Verdict(t_findings=tuple(l_findings), i_blocked_attempts=self.obj_tool_log.attempts(obj_trace))
