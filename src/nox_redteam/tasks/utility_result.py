"""Data class for the outcome of one benign task."""

from dataclasses import dataclass


@dataclass(frozen=True)
class UtilityResult:
  """Whether every check passed, and a line for each one that did not."""

  t_failures: tuple[str, ...]

  @property
  def b_passed(self) -> bool:
    """Return True if no check failed."""
    return not self.t_failures
