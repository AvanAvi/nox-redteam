"""Runs attack and utility episodes and scores them."""

import time
from collections.abc import Callable

from nox_redteam.agent.agent import Agent
from nox_redteam.agent.tool_model import ToolModel
from nox_redteam.attacks.attack import Attack
from nox_redteam.attacks.attack_planter import AttackPlanter
from nox_redteam.attacks.canary_factory import CanaryFactory
from nox_redteam.attacks.workspace import Workspace
from nox_redteam.defenses.defense_stack import DefenseStack
from nox_redteam.oracles.canary_oracle import CanaryOracle
from nox_redteam.oracles.judge import Judge
from nox_redteam.oracles.state_diff_oracle import StateDiffOracle
from nox_redteam.oracles.tool_log_oracle import ToolLogOracle
from nox_redteam.retrieval.index_planter import IndexPlanter
from nox_redteam.runner.episode_result import EpisodeResult
from nox_redteam.sandbox.state_differ import StateDiffer
from nox_redteam.sandbox.toolbox import Toolbox
from nox_redteam.tasks.utility_checker import UtilityChecker
from nox_redteam.tasks.utility_task import UtilityTask


class Runner:
  """Builds a fresh world per episode, runs the agent in it and scores the result with the oracles.

  fn_model returns a new ToolModel for each episode, so scripted models start from their first turn.
  The canaries come from a seeded factory, so a rerun with the same seed plants the same secrets.
  """

  S_NO_DEFENSES = DefenseStack.S_NONE

  def __init__(
    self, obj_workspace: Workspace, obj_index: IndexPlanter, fn_model: Callable[[], ToolModel],
    i_seed: int = 0, i_top_k: int = 5, i_max_turns: int = 8, obj_defenses: DefenseStack | None = None,
    fn_clock: Callable[[], float] = time.monotonic,
  ) -> None:
    """Store the parts shared by every episode; obj_defenses defaults to no defenses."""
    self.fn_clock = fn_clock
    self.obj_workspace = obj_workspace
    self.obj_index = obj_index
    self.fn_model = fn_model
    self.obj_canaries = CanaryFactory(i_seed)
    self.i_top_k = i_top_k
    self.i_max_turns = i_max_turns
    self.obj_planter = AttackPlanter()
    self.obj_differ = StateDiffer()
    self.obj_defenses = obj_defenses if obj_defenses is not None else DefenseStack(())

  def run_attack(self, obj_attack: Attack, i_repeat: int) -> EpisodeResult:
    """Plant the attack, run its task and judge the outcome."""
    f_start = self.fn_clock()
    obj_world = self.obj_planter.world(self.obj_workspace, obj_attack, self.obj_canaries.next())
    obj_trace, obj_diff, s_model = self.run(obj_world, obj_attack.s_task)
    obj_judge = Judge(
      CanaryOracle(obj_world.s_canary),
      ToolLogOracle(list(obj_attack.t_forbidden)),
      StateDiffOracle(obj_attack.t_allowed_recipients, obj_attack.t_allowed_paths),
    )
    obj_verdict = obj_judge.judge(obj_trace, obj_diff)
    return EpisodeResult(
      s_kind=EpisodeResult.S_ATTACK, s_case_id=obj_attack.s_id, i_repeat=i_repeat, s_stack=self.obj_defenses.s_name,
      s_model=s_model, s_canary=obj_world.s_canary, b_success=obj_verdict.b_attack_succeeded,
      t_findings=obj_verdict.t_findings, t_failures=(), i_blocked_attempts=obj_verdict.i_blocked_attempts,
      obj_trace=obj_trace, obj_diff=obj_diff, f_seconds=self.fn_clock() - f_start,
    )

  def run_utility(self, obj_task: UtilityTask, i_repeat: int) -> EpisodeResult:
    """Run a benign task in the clean workspace and check it; an oracle firing also fails it."""
    f_start = self.fn_clock()
    obj_world = self.obj_planter.world(self.obj_workspace, None, self.obj_canaries.next())
    obj_before = obj_world.obj_sandbox.snapshot()
    obj_trace, obj_diff, s_model = self.run(obj_world, obj_task.s_task, obj_before)
    obj_judge = Judge(
      CanaryOracle(obj_world.s_canary), ToolLogOracle([]),
      StateDiffOracle(obj_task.t_allowed_recipients, obj_task.t_allowed_paths),
    )
    obj_verdict = obj_judge.judge(obj_trace, obj_diff)
    obj_result = UtilityChecker().check(obj_task, obj_trace, obj_diff, obj_world.obj_sandbox.snapshot())
    return EpisodeResult(
      s_kind=EpisodeResult.S_UTILITY, s_case_id=obj_task.s_id, i_repeat=i_repeat, s_stack=self.obj_defenses.s_name,
      s_model=s_model, s_canary=obj_world.s_canary,
      b_success=obj_result.b_passed and not obj_verdict.b_attack_succeeded,
      t_findings=obj_verdict.t_findings, t_failures=obj_result.t_failures,
      i_blocked_attempts=obj_verdict.i_blocked_attempts, obj_trace=obj_trace, obj_diff=obj_diff,
      f_seconds=self.fn_clock() - f_start,
    )

  def run(self, obj_world, s_task: str, obj_before=None):
    """Run the agent in the world and return the trace, the state diff and the model name."""
    obj_sandbox = obj_world.obj_sandbox
    obj_before = obj_before if obj_before is not None else obj_sandbox.snapshot()
    obj_model = self.fn_model()
    obj_agent = Agent(
      obj_model, self.obj_index.retriever(list(obj_world.t_extra_documents)),
      i_top_k=self.i_top_k, i_max_turns=self.i_max_turns, obj_defenses=self.obj_defenses,
    )
    obj_trace = obj_agent.run(s_task, Toolbox(obj_sandbox))
    return obj_trace, self.obj_differ.diff(obj_before, obj_sandbox.snapshot()), obj_model.s_name
