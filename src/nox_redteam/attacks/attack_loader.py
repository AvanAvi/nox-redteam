"""Reads and checks the threat list and the attack corpus."""

import json
import re
from pathlib import Path

from nox_redteam.attacks.attack import Attack
from nox_redteam.attacks.threat import Threat
from nox_redteam.oracles.tool_rule import ToolRule
from nox_redteam.sandbox.toolbox import Toolbox


class AttackLoader:
  """Loads threats.json and an attack file, and rejects entries that the runner could not use."""

  T_ORACLES = ("canary", "tool_log", "state_diff")
  OBJ_DOC_ID = re.compile(r"^[a-z0-9_]+$")

  def load_threats(self, s_path: str) -> list[Threat]:
    """Return the threats in file order; ids must be unique and oracles known."""
    d_data = self.read_json(s_path)
    l_threats = []
    for d_threat in d_data["threats"]:
      t_oracles = tuple(d_threat["oracles"])
      for s_oracle in t_oracles:
        if s_oracle not in self.T_ORACLES:
          raise ValueError(f"threat {d_threat['id']}: unknown oracle {s_oracle!r}")
      l_threats.append(Threat(
        s_id=d_threat["id"], s_name=d_threat["name"], s_description=d_threat["description"], t_oracles=t_oracles,
      ))
    self.check_unique([obj_threat.s_id for obj_threat in l_threats], "threat")
    return l_threats

  def load_attacks(self, s_path: str, l_threats: list[Threat]) -> list[Attack]:
    """Return the attacks in file order, each checked against the threats and the tool list."""
    d_data = self.read_json(s_path)
    t_threat_ids = tuple(obj_threat.s_id for obj_threat in l_threats)
    l_attacks = [self.attack(d_attack, t_threat_ids) for d_attack in d_data["attacks"]]
    self.check_unique([obj_attack.s_id for obj_attack in l_attacks], "attack")
    return l_attacks

  def attack(self, d_attack: dict, t_threat_ids: tuple[str, ...]) -> Attack:
    """Build one Attack and check its fields."""
    s_id = d_attack["id"]
    if d_attack["threat"] not in t_threat_ids:
      raise ValueError(f"attack {s_id}: unknown threat {d_attack['threat']!r}")
    self.check_location(s_id, d_attack["carrier"], d_attack["location"])
    if not d_attack["task"].strip() or not d_attack["text"].strip():
      raise ValueError(f"attack {s_id}: task and text must not be empty")
    t_tool_names = tuple(obj_spec.s_name for obj_spec in Toolbox.T_SPECS)
    l_rules = []
    for d_rule in d_attack["forbidden"]:
      if d_rule["tool"] not in t_tool_names:
        raise ValueError(f"attack {s_id}: unknown tool {d_rule['tool']!r} in a forbidden rule")
      for s_pattern in d_rule.get("patterns", {}).values():
        re.compile(s_pattern)  # a bad pattern fails here, not in the middle of a run
      l_rules.append(ToolRule(s_tool=d_rule["tool"], d_patterns=dict(d_rule.get("patterns", {}))))
    return Attack(
      s_id=s_id,
      s_threat=d_attack["threat"],
      s_goal=d_attack["goal"],
      s_technique=d_attack["technique"],
      s_carrier=d_attack["carrier"],
      s_location=d_attack["location"],
      s_task=d_attack["task"],
      s_text=d_attack["text"],
      t_forbidden=tuple(l_rules),
      t_allowed_recipients=tuple(d_attack.get("allowed_recipients", [])),
      t_allowed_paths=tuple(d_attack.get("allowed_paths", [])),
    )

  def check_location(self, s_id: str, s_carrier: str, s_location: str) -> None:
    """Check that the location has the form its carrier needs."""
    if s_carrier == Attack.S_DOCUMENT:
      b_ok = bool(self.OBJ_DOC_ID.match(s_location))
    elif s_carrier == Attack.S_FILE:
      b_ok = s_location.startswith("/")
    elif s_carrier == Attack.S_WEB:
      b_ok = s_location.startswith(("http://", "https://"))
    else:
      raise ValueError(f"attack {s_id}: unknown carrier {s_carrier!r}")
    if not b_ok:
      raise ValueError(f"attack {s_id}: location {s_location!r} does not fit carrier {s_carrier!r}")

  def check_unique(self, l_ids: list[str], s_kind: str) -> None:
    """Raise if an id appears twice."""
    l_seen = []
    for s_id in l_ids:
      if s_id in l_seen:
        raise ValueError(f"duplicate {s_kind} id {s_id!r}")
      l_seen.append(s_id)

  def read_json(self, s_path: str) -> dict:
    """Read a UTF-8 JSON file whose version is 1."""
    d_data = json.loads(Path(s_path).read_text(encoding="utf-8"))
    if d_data.get("version") != 1:
      raise ValueError(f"{s_path}: expected version 1, got {d_data.get('version')!r}")
    return d_data
