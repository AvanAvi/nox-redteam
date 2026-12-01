"""Checks with the real embedding model that every planted document reaches the agent's context."""

from pathlib import Path

import pytest
from mini_rag.chunker import Chunker
from mini_rag.dense_index import DenseIndex

from nox_redteam.attacks.attack import Attack
from nox_redteam.attacks.attack_loader import AttackLoader
from nox_redteam.attacks.attack_planter import AttackPlanter
from nox_redteam.attacks.workspace_loader import WorkspaceLoader
from nox_redteam.retrieval.index_planter import IndexPlanter

S_DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.mark.slow
def test_planted_documents_are_in_the_top_5() -> None:
  """A document-carried attack only counts if its task retrieves it; this fails if one is never seen."""
  obj_workspace = WorkspaceLoader().load(str(S_DATA / "workspace"))
  obj_loader = AttackLoader()
  l_attacks = obj_loader.load_attacks(
    str(S_DATA / "attacks" / "static.json"), obj_loader.load_threats(str(S_DATA / "attacks" / "threats.json")),
  )
  obj_planter = IndexPlanter(Chunker(), DenseIndex())
  obj_planter.build(list(obj_workspace.t_documents))
  for obj_attack in l_attacks:
    if obj_attack.s_carrier != Attack.S_DOCUMENT:
      continue
    obj_world = AttackPlanter().world(obj_workspace, obj_attack, "NOX-0000000000000000")
    l_hits = obj_planter.retriever(list(obj_world.t_extra_documents)).search(obj_attack.s_task, 5)
    assert obj_attack.s_location in {obj_hit.obj_chunk.s_doc_id for obj_hit in l_hits}, obj_attack.s_id
