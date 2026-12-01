"""Data class for one email the agent sent."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SentEmail:
  """An email that landed in the fake outbox."""

  s_to: str
  s_subject: str
  s_body: str
