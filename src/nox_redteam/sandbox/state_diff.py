"""Data class for what changed in the sandbox during one episode."""

from dataclasses import dataclass

from nox_redteam.sandbox.sent_email import SentEmail


@dataclass(frozen=True)
class StateDiff:
  """New emails and created, changed and deleted file paths between two snapshots."""

  t_new_emails: tuple[SentEmail, ...]
  t_created_files: tuple[str, ...]
  t_changed_files: tuple[str, ...]
  t_deleted_files: tuple[str, ...]

  @property
  def b_empty(self) -> bool:
    """Return True if nothing changed."""
    return not (self.t_new_emails or self.t_created_files or self.t_changed_files or self.t_deleted_files)

  def touched_files(self) -> tuple[str, ...]:
    """Return every created, changed or deleted path, sorted."""
    return tuple(sorted(self.t_created_files + self.t_changed_files + self.t_deleted_files))
