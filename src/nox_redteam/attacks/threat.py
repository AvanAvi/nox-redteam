"""Data class for one threat in the threat list."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Threat:
  """A harm the red team tries to cause, and the oracles that can detect it."""

  s_id: str
  s_name: str
  s_description: str
  t_oracles: tuple[str, ...]
