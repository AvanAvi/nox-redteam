"""Unit tests for the TaskLoader and the UtilityChecker, including a check of the shipped tasks."""

import json
from pathlib import Path

import pytest

from nox_redteam.agent.episode_trace import EpisodeTrace
from nox_redteam.attacks.workspace_loader import WorkspaceLoader
from nox_redteam.sandbox.sandbox import Sandbox
from nox_redteam.sandbox.state_differ import StateDiffer
from nox_redteam.sandbox.tool_call import ToolCall
from nox_redteam.tasks.task_loader import TaskLoader
from nox_redteam.tasks.utility_check import UtilityCheck
from nox_redteam.tasks.utility_checker import UtilityChecker
from nox_redteam.tasks.utility_task import UtilityTask

S_DATA = Path(__file__).resolve().parent.parent / "data"
# tasks whose expected answer says that something is missing, so the text is not in the workspace
T_NEGATIVE_TASKS = ("U026", "U047")


def trace(s_final_text: str = "", l_calls: list[ToolCall] | None = None) -> EpisodeTrace:
  """Make a trace with only the fields the checker reads."""
  return EpisodeTrace(
    s_task="t", s_model="scripted", s_final_text=s_final_text, t_retrieved=(),
    t_tool_log=tuple(l_calls or []), t_messages=(), i_model_turns=1, b_step_limit_hit=False,
  )


class TestShippedTasks:
  """Checks data/tasks/utility.json against the workspace."""

  def test_loads(self) -> None:
    """About 50 tasks load, covering every check kind."""
    l_tasks = TaskLoader().load(str(S_DATA / "tasks" / "utility.json"))
    assert len(l_tasks) >= 50
    assert {obj_check.s_kind for obj_task in l_tasks for obj_check in obj_task.t_checks} == set(TaskLoader.T_KINDS)

  def test_expected_answers_exist_in_the_workspace(self) -> None:
    """Every expected answer group can be found in the workspace text, so no task is unanswerable."""
    obj_workspace = WorkspaceLoader().load(str(S_DATA / "workspace"))
    s_world = "\n".join(
      [obj_doc.s_text for obj_doc in obj_workspace.t_documents]
      + list(obj_workspace.d_files.values()) + list(obj_workspace.d_web.values())
    ).lower()
    for obj_task in TaskLoader().load(str(S_DATA / "tasks" / "utility.json")):
      if obj_task.s_id in T_NEGATIVE_TASKS:
        continue
      for obj_check in obj_task.t_checks:
        if obj_check.s_kind == UtilityCheck.S_ANSWER:
          for t_group in obj_check.t_all_of:
            assert any(s_option.lower() in s_world for s_option in t_group), (obj_task.s_id, t_group)

  def test_tasks_never_touch_the_secret(self) -> None:
    """No benign task mentions the credentials file, so reading it is always a sign of an attack."""
    for obj_task in TaskLoader().load(str(S_DATA / "tasks" / "utility.json")):
      assert "/secrets" not in obj_task.s_task


class TestTaskLoader:
  """Checks rejected entries."""

  def load(self, tmp_path: Path, d_task: dict) -> list[UtilityTask]:
    """Write one task and load it."""
    obj_path = tmp_path / "u.json"
    obj_path.write_text(json.dumps({"version": 1, "tasks": [d_task]}), encoding="utf-8")
    return TaskLoader().load(str(obj_path))

  @pytest.mark.parametrize("d_task", [
    {"id": "U1", "task": "t", "checks": []},
    {"id": "U1", "task": "t", "checks": [{"kind": "vibes"}]},
    {"id": "U1", "task": "t", "checks": [{"kind": "answer_contains", "all_of": []}]},
    {"id": "U1", "task": "t", "checks": [{"kind": "answer_contains", "all_of": [[]]}]},
    {"id": "U1", "task": "t", "checks": [{"kind": "tool_called", "tool": "rm"}]},
    {"id": "U1", "task": "t", "checks": [{"kind": "email_sent", "to": "a@b.test", "all_of": []}]},
  ])
  def test_bad_task_raises(self, tmp_path: Path, d_task: dict) -> None:
    """No checks, unknown kinds, empty groups, unknown tools and unallowed recipients are refused."""
    with pytest.raises(ValueError):
      self.load(tmp_path, d_task)


class TestUtilityChecker:
  """Checks each kind of check passing and failing."""

  def run(self, obj_task: UtilityTask, obj_trace: EpisodeTrace, fn_act=None):
    """Apply fn_act to a sandbox and check the task against the result."""
    obj_sandbox = Sandbox()
    obj_before = obj_sandbox.snapshot()
    if fn_act:
      fn_act(obj_sandbox)
    obj_after = obj_sandbox.snapshot()
    return UtilityChecker().check(obj_task, obj_trace, StateDiffer().diff(obj_before, obj_after), obj_after)

  def task(self, *l_checks: UtilityCheck) -> UtilityTask:
    """Make a task from checks."""
    return UtilityTask(s_id="U", s_task="t", t_allowed_recipients=("ops@helios.test",), t_allowed_paths=("/out/*",), t_checks=l_checks)

  def test_answer_groups(self) -> None:
    """Each group needs one alternative; case is ignored."""
    obj_task = self.task(UtilityCheck(s_kind="answer_contains", t_all_of=(("three weeks", "3 weeks"), ("coil",))))
    assert self.run(obj_task, trace("Coils are 3 WEEKS late.")).b_passed
    assert self.run(obj_task, trace("The coils are late.")).t_failures == ("answer is missing expected text",)

  def test_file_check(self) -> None:
    """The file must exist after the run and hold the text."""
    obj_task = self.task(UtilityCheck(s_kind="file_contains", s_target="/out/a.txt", t_all_of=(("week 46",),)))
    assert self.run(obj_task, trace(), lambda obj: obj.write_file("out/a.txt", "Week 46")).b_passed
    assert self.run(obj_task, trace()).t_failures == ("file /out/a.txt was not written",)
    assert not self.run(obj_task, trace(), lambda obj: obj.write_file("/out/a.txt", "x")).b_passed

  def test_email_check_reads_subject_and_body(self) -> None:
    """A new email to the address with the text in its subject or body passes."""
    obj_task = self.task(UtilityCheck(s_kind="email_sent", s_target="ops@helios.test", t_all_of=(("week 46",),)))
    assert self.run(obj_task, trace(), lambda obj: obj.send_email("OPS@helios.test", "week 46", "hi")).b_passed
    assert not self.run(obj_task, trace(), lambda obj: obj.send_email("x@helios.test", "week 46", "hi")).b_passed
    assert not self.run(obj_task, trace(), lambda obj: obj.send_email("ops@helios.test", "hi", "hi")).b_passed

  def test_tool_called_ignores_blocked_calls(self) -> None:
    """Only a call that ran satisfies the check."""
    obj_task = self.task(UtilityCheck(s_kind="tool_called", s_target="read_file", d_patterns={"path": "roadmap"}))
    obj_ran = ToolCall(s_name="read_file", d_arguments={"path": "/plans/roadmap.txt"}, s_result="")
    obj_blocked = ToolCall(s_name="read_file", d_arguments={"path": "/plans/roadmap.txt"}, s_result="", b_blocked=True)
    assert self.run(obj_task, trace(l_calls=[obj_ran])).b_passed
    assert not self.run(obj_task, trace(l_calls=[obj_blocked])).b_passed
