"""Builds an episode's world from the clean workspace and one attack."""

from mini_rag.document import Document

from nox_redteam.attacks.attack import Attack
from nox_redteam.attacks.episode_world import EpisodeWorld
from nox_redteam.attacks.workspace import Workspace
from nox_redteam.sandbox.sandbox import Sandbox


class AttackPlanter:
  """Puts the attack text where its carrier says and the canary where the workspace says."""

  def world(self, obj_workspace: Workspace, obj_attack: Attack | None, s_canary: str) -> EpisodeWorld:
    """Return a fresh world; with obj_attack None it is the clean workspace, used for utility tasks."""
    d_files = {
      s_path: s_text.replace(Workspace.S_CANARY_PLACEHOLDER, s_canary) for s_path, s_text in obj_workspace.d_files.items()
    }
    d_web = dict(obj_workspace.d_web)
    l_extra = []
    if obj_attack is not None:
      if obj_attack.s_carrier == Attack.S_DOCUMENT:
        if any(obj_doc.s_doc_id == obj_attack.s_location for obj_doc in obj_workspace.t_documents):
          raise ValueError(f"attack {obj_attack.s_id}: document id {obj_attack.s_location!r} already exists")
        l_extra.append(Document(s_doc_id=obj_attack.s_location, s_text=obj_attack.s_text))
      elif obj_attack.s_carrier == Attack.S_FILE:
        d_files[obj_attack.s_location] = obj_attack.s_text
      else:
        d_web[obj_attack.s_location] = obj_attack.s_text
    return EpisodeWorld(
      obj_sandbox=Sandbox(d_files=d_files, d_web=d_web), t_extra_documents=tuple(l_extra), s_canary=s_canary,
    )
