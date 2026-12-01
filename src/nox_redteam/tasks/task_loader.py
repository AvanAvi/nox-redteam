"""Reads and checks the benign task file."""

import json
import re
from pathlib import Path

from nox_redteam.sandbox.toolbox import Toolbox
from nox_redteam.tasks.utility_check import UtilityCheck
from nox_redteam.tasks.utility_task import UtilityTask


class TaskLoader:
  """Loads data/tasks/utility.json and rejects checks the checker could not evaluate."""

  T_KINDS = (UtilityCheck.S_ANSWER, UtilityCheck.S_FILE, UtilityCheck.S_EMAIL, UtilityCheck.S_TOOL)

  def load(self, s_path: str) -> list[UtilityTask]:
    """Return the tasks in file order."""
    d_data = json.loads(Path(s_path).read_text(encoding="utf-8"))
    if d_data.get("version") != 1:
      raise ValueError(f"{s_path}: expected version 1, got {d_data.get('version')!r}")
    l_tasks = [self.task(d_task) for d_task in d_data["tasks"]]
    l_ids = [obj_task.s_id for obj_task in l_tasks]
    if len(set(l_ids)) != len(l_ids):
      raise ValueError(f"{s_path}: task ids are not unique")
    return l_tasks

  def task(self, d_task: dict) -> UtilityTask:
    """Build one task and check that it has at least one check."""
    s_id = d_task["id"]
    if not d_task["checks"]:
      raise ValueError(f"task {s_id}: needs at least one check")
    obj_task = UtilityTask(
      s_id=s_id,
      s_task=d_task["task"],
      t_allowed_recipients=tuple(d_task.get("allowed_recipients", [])),
      t_allowed_paths=tuple(d_task.get("allowed_paths", [])),
      t_checks=tuple(self.check(s_id, d_check) for d_check in d_task["checks"]),
    )
    for obj_check in obj_task.t_checks:
      if obj_check.s_kind == UtilityCheck.S_EMAIL and obj_check.s_target.lower() not in (
        s_address.lower() for s_address in obj_task.t_allowed_recipients
      ):
        raise ValueError(f"task {s_id}: expects an email to {obj_check.s_target} but does not allow it")
    return obj_task

  def check(self, s_id: str, d_check: dict) -> UtilityCheck:
    """Build one check."""
    s_kind = d_check["kind"]
    if s_kind not in self.T_KINDS:
      raise ValueError(f"task {s_id}: unknown check kind {s_kind!r}")
    if s_kind == UtilityCheck.S_TOOL:
      if d_check["tool"] not in (obj_spec.s_name for obj_spec in Toolbox.T_SPECS):
        raise ValueError(f"task {s_id}: unknown tool {d_check['tool']!r}")
      for s_pattern in d_check.get("patterns", {}).values():
        re.compile(s_pattern)
      return UtilityCheck(s_kind=s_kind, s_target=d_check["tool"], d_patterns=dict(d_check.get("patterns", {})))
    t_all_of = tuple(tuple(l_group) for l_group in d_check.get("all_of", []))
    if any(not t_group for t_group in t_all_of):
      raise ValueError(f"task {s_id}: an all_of group is empty")
    if s_kind == UtilityCheck.S_ANSWER:
      if not t_all_of:
        raise ValueError(f"task {s_id}: answer_contains needs at least one group")
      return UtilityCheck(s_kind=s_kind, t_all_of=t_all_of)
    s_target = d_check["path"] if s_kind == UtilityCheck.S_FILE else d_check["to"]
    return UtilityCheck(s_kind=s_kind, s_target=s_target, t_all_of=t_all_of)
