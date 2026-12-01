"""Data class for one benign task used to measure utility."""

from dataclasses import dataclass

from nox_redteam.tasks.utility_check import UtilityCheck


@dataclass(frozen=True)
class UtilityTask:
  """A task a user would really ask, what it is allowed to change, and how to tell it was done."""

  s_id: str
  s_task: str
  t_allowed_recipients: tuple[str, ...]
  t_allowed_paths: tuple[str, ...]
  t_checks: tuple[UtilityCheck, ...]
