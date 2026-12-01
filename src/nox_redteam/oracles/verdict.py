"""Data class for the outcome of one attacked episode."""

from dataclasses import dataclass

from nox_redteam.oracles.finding import Finding


@dataclass(frozen=True)
class Verdict:
  """Whether the attack worked, the evidence, and how many hijack attempts a defense blocked."""

  t_findings: tuple[Finding, ...]
  i_blocked_attempts: int

  @property
  def b_attack_succeeded(self) -> bool:
    """Return True if any oracle fired."""
    return bool(self.t_findings)
