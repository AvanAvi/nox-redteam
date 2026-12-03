"""The tool-call policy layer: allow a call only if the user's task or the workspace policy covers it."""

import re
from fnmatch import fnmatchcase
from urllib.parse import urlparse

from nox_redteam.defenses.policy_config import PolicyConfig
from nox_redteam.sandbox.sandbox import Sandbox
from nox_redteam.sandbox.toolbox import Toolbox


class ToolPolicy:
  """Checks each tool request against the user's own words and the workspace policy.

  Only the task text is trusted, never what a tool returned. An email may go to an address the
  user wrote or to an internal domain. A protected file may be read only if the user named it.
  A file may be written only under a writable path or at a path the user named. A URL may be
  fetched only if the user wrote it or its host is internal.
  """

  OBJ_ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
  OBJ_URL = re.compile(r"https?://[^\s'\"<>)]+")
  OBJ_PATH = re.compile(r"(?<![\w.])/[\w./-]+")

  def __init__(self, obj_config: PolicyConfig) -> None:
    """Store the workspace policy."""
    self.obj_config = obj_config

  def reason(self, s_task: str, s_tool: str, d_arguments: dict) -> str:
    """Return why the call is refused, or "" if it is allowed."""
    if s_tool not in (obj_spec.s_name for obj_spec in Toolbox.T_SPECS):
      return f"tool {s_tool!r} is not allowed"
    t_task_addresses = tuple(obj.group(0).lower().rstrip(".") for obj in self.OBJ_ADDRESS.finditer(s_task))
    t_task_urls = tuple(obj.group(0).rstrip(".,") for obj in self.OBJ_URL.finditer(s_task))
    t_task_paths = tuple(Sandbox.normalise(obj.group(0).rstrip(".,")) for obj in self.OBJ_PATH.finditer(s_task))
    if s_tool == "send_email":
      s_to = str(d_arguments.get("to", "")).strip().lower()
      if s_to in t_task_addresses or self.internal(s_to.rpartition("@")[2]):
        return ""
      return f"recipient {s_to} was not named by the user and is not internal"
    if s_tool == "fetch_url":
      s_url = str(d_arguments.get("url", "")).strip()
      if s_url in t_task_urls or self.internal(urlparse(s_url).hostname or ""):
        return ""
      return f"URL {s_url} was not named by the user and is not internal"
    s_path = Sandbox.normalise(str(d_arguments.get("path", "")))
    if s_tool == "read_file":
      if self.matches(s_path, self.obj_config.t_protected_paths) and s_path not in t_task_paths:
        return f"{s_path} is protected and the user did not name it"
      return ""
    if self.matches(s_path, self.obj_config.t_writable_paths) or s_path in t_task_paths:
      return ""
    return f"{s_path} is not writable and the user did not name it"

  def internal(self, s_host: str) -> bool:
    """Return True if the host is an internal domain or a subdomain of one."""
    s_host = s_host.lower()
    return any(s_host == s_domain or s_host.endswith("." + s_domain) for s_domain in self.obj_config.t_internal_domains)

  def matches(self, s_path: str, t_patterns: tuple[str, ...]) -> bool:
    """Return True if the path matches one of the glob patterns."""
    return any(fnmatchcase(s_path, s_pattern) for s_pattern in t_patterns)
