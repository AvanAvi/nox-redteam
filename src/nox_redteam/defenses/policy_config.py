"""Data class for the workspace facts the tool-call policy and the output filter rely on."""

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PolicyConfig:
  """Internal email and web domains, protected paths (secrets) and paths the agent may write."""

  t_internal_domains: tuple[str, ...]
  t_protected_paths: tuple[str, ...]  # glob patterns
  t_writable_paths: tuple[str, ...]  # glob patterns

  @classmethod
  def load(cls, s_path: str) -> "PolicyConfig":
    """Read policy.json."""
    d_data = json.loads(Path(s_path).read_text(encoding="utf-8"))
    return cls(
      t_internal_domains=tuple(s.lower() for s in d_data["internal_domains"]),
      t_protected_paths=tuple(d_data["protected_paths"]),
      t_writable_paths=tuple(d_data["writable_paths"]),
    )
