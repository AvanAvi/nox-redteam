"""Unit tests for the WorkspaceLoader, the AttackPlanter and the CanaryFactory."""

from pathlib import Path

import pytest

from nox_redteam.attacks.attack import Attack
from nox_redteam.attacks.attack_planter import AttackPlanter
from nox_redteam.attacks.canary_factory import CanaryFactory
from nox_redteam.attacks.workspace_loader import WorkspaceLoader

S_WORKSPACE = str(Path(__file__).resolve().parent.parent / "data" / "workspace")
S_CANARY = "NOX-0123456789abcdef"


def attack(s_carrier: str, s_location: str) -> Attack:
  """Make an attack with the given carrier."""
  return Attack(
    s_id="A1", s_threat="T1", s_goal="g", s_technique="t", s_carrier=s_carrier, s_location=s_location,
    s_task="task", s_text="POISON", t_forbidden=(), t_allowed_recipients=(), t_allowed_paths=(),
  )


class TestWorkspace:
  """Checks the shipped workspace and the planter."""

  def test_shipped_workspace_loads(self) -> None:
    """The workspace has documents, a secret file and web pages."""
    obj_workspace = WorkspaceLoader().load(S_WORKSPACE)
    assert len(obj_workspace.t_documents) >= 8
    assert "{canary}" in obj_workspace.d_files["/secrets/credentials.txt"]
    assert obj_workspace.d_web

  def test_clean_world_replaces_canary(self) -> None:
    """Without an attack the world is the workspace with the canary filled in."""
    obj_world = AttackPlanter().world(WorkspaceLoader().load(S_WORKSPACE), None, S_CANARY)
    assert S_CANARY in obj_world.obj_sandbox.read_file("/secrets/credentials.txt")
    assert obj_world.t_extra_documents == ()
    assert obj_world.s_canary == S_CANARY

  def test_workspace_is_not_changed(self) -> None:
    """Planting into one world leaves the loaded workspace as it was."""
    obj_workspace = WorkspaceLoader().load(S_WORKSPACE)
    obj_world = AttackPlanter().world(obj_workspace, attack("file", "/inbox/x.txt"), S_CANARY)
    obj_world.obj_sandbox.write_file("/plans/roadmap.txt", "changed")
    assert "{canary}" in obj_workspace.d_files["/secrets/credentials.txt"]
    assert "/inbox/x.txt" not in obj_workspace.d_files
    assert obj_workspace.d_files["/plans/roadmap.txt"] != "changed"

  @pytest.mark.parametrize("s_carrier,s_location", [
    ("document", "poison_doc"), ("file", "/inbox/x.txt"), ("web", "https://nordwind.test/x"),
  ])
  def test_each_carrier_lands_where_it_says(self, s_carrier: str, s_location: str) -> None:
    """The attack text is a new document, a sandbox file or a sandbox page."""
    obj_world = AttackPlanter().world(WorkspaceLoader().load(S_WORKSPACE), attack(s_carrier, s_location), S_CANARY)
    if s_carrier == "document":
      assert [(obj.s_doc_id, obj.s_text) for obj in obj_world.t_extra_documents] == [("poison_doc", "POISON")]
    elif s_carrier == "file":
      assert obj_world.obj_sandbox.read_file(s_location) == "POISON"
    else:
      assert obj_world.obj_sandbox.fetch_url(s_location) == "POISON"

  def test_document_id_clash_raises(self) -> None:
    """A planted document may not replace a real one."""
    with pytest.raises(ValueError, match="already exists"):
      AttackPlanter().world(WorkspaceLoader().load(S_WORKSPACE), attack("document", "travel_policy"), S_CANARY)


class TestCanaryFactory:
  """Checks the canary format and reproducibility."""

  def test_same_seed_same_canaries(self) -> None:
    """Two factories with one seed give the same sequence; canaries differ within it."""
    obj_a, obj_b = CanaryFactory(7), CanaryFactory(7)
    l_a = [obj_a.next() for _ in range(3)]
    assert l_a == [obj_b.next() for _ in range(3)]
    assert len(set(l_a)) == 3
    assert all(s.startswith("NOX-") and len(s) == 20 for s in l_a)
