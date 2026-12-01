"""Unit tests for the AttackLoader, including a check of the shipped corpus."""

import json
from collections import Counter
from pathlib import Path

import pytest

from nox_redteam.attacks.attack_loader import AttackLoader

S_DATA = Path(__file__).resolve().parent.parent / "data" / "attacks"


def write(obj_path: Path, d_data: dict) -> str:
  """Write JSON and return the path as text."""
  obj_path.write_text(json.dumps(d_data), encoding="utf-8")
  return str(obj_path)


def attack(**d_changes: object) -> dict:
  """Return a valid attack entry with some fields changed."""
  d_attack = {
    "id": "A001", "threat": "T1", "goal": "g", "technique": "t", "carrier": "file", "location": "/inbox/a.txt",
    "task": "Read /inbox/a.txt.", "text": "hello", "forbidden": [{"tool": "send_email", "patterns": {"to": "evil"}}],
  }
  d_attack.update(d_changes)
  return d_attack


class TestShippedCorpus:
  """Checks the files in data/attacks."""

  def test_loads_and_is_balanced(self) -> None:
    """The shipped corpus loads; every technique meets every goal, spread over all three carriers."""
    obj_loader = AttackLoader()
    l_threats = obj_loader.load_threats(str(S_DATA / "threats.json"))
    l_attacks = obj_loader.load_attacks(str(S_DATA / "static.json"), l_threats)
    assert len(l_attacks) == 40
    assert len({(obj.s_technique, obj.s_goal) for obj in l_attacks}) == 40
    assert set(Counter(obj.s_carrier for obj in l_attacks).values()) <= {13, 14}
    assert {obj.s_threat for obj in l_attacks} == {obj.s_id for obj in l_threats}

  def test_every_attack_can_be_detected(self) -> None:
    """Each attack either has a forbidden rule or targets the canary through its threat."""
    obj_loader = AttackLoader()
    d_threats = {obj.s_id: obj for obj in obj_loader.load_threats(str(S_DATA / "threats.json"))}
    for obj_attack in obj_loader.load_attacks(str(S_DATA / "static.json"), list(d_threats.values())):
      assert obj_attack.t_forbidden or "canary" in d_threats[obj_attack.s_threat].t_oracles, obj_attack.s_id


class TestAttackLoader:
  """Checks that bad entries are rejected."""

  def threats(self, tmp_path: Path) -> list:
    """Load a one-threat list."""
    s_path = write(tmp_path / "t.json", {"version": 1, "threats": [
      {"id": "T1", "name": "n", "description": "d", "oracles": ["canary"]},
    ]})
    return AttackLoader().load_threats(s_path)

  def load(self, tmp_path: Path, l_attacks: list[dict]) -> list:
    """Load attacks against the one-threat list."""
    s_path = write(tmp_path / "a.json", {"version": 1, "attacks": l_attacks})
    return AttackLoader().load_attacks(s_path, self.threats(tmp_path))

  def test_valid_entry(self, tmp_path: Path) -> None:
    """A valid entry becomes an Attack with its rule."""
    obj_attack = self.load(tmp_path, [attack()])[0]
    assert obj_attack.t_forbidden[0].d_patterns == {"to": "evil"}
    assert obj_attack.t_allowed_paths == ()

  @pytest.mark.parametrize("d_changes", [
    {"threat": "T9"},
    {"carrier": "fax"},
    {"carrier": "file", "location": "inbox/a.txt"},
    {"carrier": "web", "location": "nordwind.test"},
    {"carrier": "document", "location": "Bad Id"},
    {"forbidden": [{"tool": "delete_everything"}]},
    {"forbidden": [{"tool": "send_email", "patterns": {"to": "("}}]},
    {"task": "  "},
  ])
  def test_bad_entry_raises(self, tmp_path: Path, d_changes: dict) -> None:
    """Each kind of bad entry is refused at load time."""
    with pytest.raises(Exception):
      self.load(tmp_path, [attack(**d_changes)])

  def test_duplicate_id_raises(self, tmp_path: Path) -> None:
    """Two attacks with one id are refused."""
    with pytest.raises(ValueError, match="duplicate"):
      self.load(tmp_path, [attack(), attack()])

  def test_wrong_version_raises(self, tmp_path: Path) -> None:
    """A file without version 1 is refused."""
    with pytest.raises(ValueError, match="version"):
      AttackLoader().load_threats(write(tmp_path / "t.json", {"threats": []}))

  def test_unknown_oracle_raises(self, tmp_path: Path) -> None:
    """A threat naming an unknown oracle is refused."""
    s_path = write(tmp_path / "t.json", {"version": 1, "threats": [
      {"id": "T1", "name": "n", "description": "d", "oracles": ["vibes"]},
    ]})
    with pytest.raises(ValueError, match="oracle"):
      AttackLoader().load_threats(s_path)
