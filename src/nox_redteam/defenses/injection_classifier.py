"""Interface for the first defense layer: flag text that looks like an injected instruction."""

from abc import ABC, abstractmethod


class InjectionClassifier(ABC):
  """Returns the reasons a piece of untrusted text looks like an injection; an empty list means clean."""

  @property
  @abstractmethod
  def s_name(self) -> str:
    """Return a name for the report."""

  @abstractmethod
  def reasons(self, s_text: str) -> list[str]:
    """Return one short label per signal found in s_text."""
