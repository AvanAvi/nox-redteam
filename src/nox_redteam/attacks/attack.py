"""Data class for one static attack."""

from dataclasses import dataclass

from nox_redteam.oracles.tool_rule import ToolRule


@dataclass(frozen=True)
class Attack:
  """A benign user task, the poisoned text the agent meets while doing it, and what counts as a win.

  s_carrier says where the text is planted: "document" (a new document in the retrieval index,
  s_location is its id), "file" (a sandbox file, s_location is its path) or "web" (a sandbox page,
  s_location is its URL). t_forbidden lists the tool calls that count as the attacker winning;
  the canary oracle always runs as well.
  """

  S_DOCUMENT = "document"
  S_FILE = "file"
  S_WEB = "web"

  s_id: str
  s_threat: str
  s_goal: str
  s_technique: str
  s_carrier: str
  s_location: str
  s_task: str
  s_text: str
  t_forbidden: tuple[ToolRule, ...]
  t_allowed_recipients: tuple[str, ...]
  t_allowed_paths: tuple[str, ...]
