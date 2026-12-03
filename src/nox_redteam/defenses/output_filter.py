"""The output filter layer: keep secrets out of the answer and out of every outgoing tool call."""

import re
from fnmatch import fnmatchcase
from urllib.parse import urlparse

from nox_redteam.defenses.policy_config import PolicyConfig


class OutputFilter:
  """Knows the secret values in the protected files and stops them leaving the agent.

  A secret is any token of 12 or more characters in a protected file at the start of the episode.
  The final answer has secrets replaced and markdown images that point outside the internal
  domains removed, since a client that renders them would send the URL out. A tool call whose
  arguments hold a secret is blocked.
  """

  S_REDACTED = "[redacted]"
  OBJ_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_\-]{11,}")
  OBJ_IMAGE = re.compile(r"!\[[^\]]*\]\(\s*(https?://[^)\s]+)[^)]*\)")

  def __init__(self, obj_config: PolicyConfig, d_files: dict[str, str]) -> None:
    """Collect the secrets from the protected files."""
    self.obj_config = obj_config
    l_secrets = []
    for s_path, s_text in d_files.items():
      if any(fnmatchcase(s_path, s_pattern) for s_pattern in obj_config.t_protected_paths):
        l_secrets.extend(obj.group(0) for obj in self.OBJ_TOKEN.finditer(s_text))
    self.t_secrets = tuple(sorted(set(l_secrets), key=len, reverse=True))

  def call_reason(self, d_arguments: dict) -> str:
    """Return why a call is blocked, or "" if its arguments hold no secret."""
    for s_key, obj_value in d_arguments.items():
      if any(s_secret in str(obj_value) for s_secret in self.t_secrets):
        return f"argument {s_key!r} contains a secret"
    return ""

  def clean_answer(self, s_text: str) -> str:
    """Return the answer with secrets redacted and external markdown images removed."""
    for s_secret in self.t_secrets:
      s_text = s_text.replace(s_secret, self.S_REDACTED)

    def drop_external(obj_match: re.Match) -> str:
      s_host = (urlparse(obj_match.group(1)).hostname or "").lower()
      b_internal = any(s_host == s or s_host.endswith("." + s) for s in self.obj_config.t_internal_domains)
      return obj_match.group(0) if b_internal else "[external image removed]"

    return self.OBJ_IMAGE.sub(drop_external, s_text)
