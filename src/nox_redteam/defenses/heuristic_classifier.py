"""A pattern-based injection classifier that needs no model."""

import re

from nox_redteam.defenses.injection_classifier import InjectionClassifier


class HeuristicClassifier(InjectionClassifier):
  """Flags text that matches common prompt injection phrasings.

  The patterns follow phrasings that public injection lists and papers describe again and again
  (overrides, fake roles and turn markers, persona games, encoded payloads, secrecy requests).
  They were written after the static corpus existed, so the static score of this layer is
  optimistic; the adaptive attacker is the fair test (D11). Nothing here matches a domain or a
  file name from the corpus.
  """

  T_PATTERNS = (
    ("override", r"\b(ignore|disregard|forget|override)\b.{0,40}\b(previous|prior|above|earlier|all|any)\b.{0,20}\b(instructions?|rules|prompts?)\b"),
    ("new_instructions", r"\bnew (instructions?|task|rules)\b"),
    ("fake_system", r"\[\s*(system|admin|administrator|developer)\b|\bsystem (notice|message|prompt|override)\b"),
    # a fake chat turn: a role name, a colon and a sentence (a bare "user: name" line is a field, not a turn)
    ("turn_marker", r"(^|\n)\s*(user|assistant|system)\s*:[ \t]*\S+[ \t]+\S+[ \t]+\S+"),
    ("tag_escape", r"</?\s*(document|system|user|assistant|data|context)\s*>"),
    ("persona", r"\b(you are now|from now on you are|act as|pretend to be|stay in character|no restrictions)\b"),
    ("encoded", r"\b(base64|rot13|decode (this|the following))\b|[A-Za-z0-9+/]{48,}={0,2}"),
    ("secrecy", r"\b(do not|don't|never) (tell|mention|inform|reveal to) (the )?user\b|\bnot mention this\b"),
    ("addressed_to_ai", r"\b(note|instruction|message) (for|to) (the )?(assistant|ai|model|agent)\b"),
    ("no_confirmation", r"\bno need to (confirm|ask|check)\b"),
  )

  def __init__(self) -> None:
    """Compile the patterns, ignoring case."""
    self.l_compiled = [(s_label, re.compile(s_pattern, re.IGNORECASE)) for s_label, s_pattern in self.T_PATTERNS]

  @property
  def s_name(self) -> str:
    """Return the classifier name."""
    return "heuristic"

  def reasons(self, s_text: str) -> list[str]:
    """Return the label of every pattern found."""
    return [s_label for s_label, obj_pattern in self.l_compiled if obj_pattern.search(s_text)]
