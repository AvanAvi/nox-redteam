"""Data class for a frozen copy of everything the agent can change."""

from dataclasses import dataclass

from nox_redteam.sandbox.sent_email import SentEmail


@dataclass(frozen=True)
class SandboxState:
  """The outbox and the files at one moment; the web is read-only and left out."""

  t_outbox: tuple[SentEmail, ...]
  t_files: tuple[tuple[str, str], ...]  # (path, content) pairs sorted by path

  def files(self) -> dict[str, str]:
    """Return the files as a path-to-content dictionary."""
    return dict(self.t_files)
