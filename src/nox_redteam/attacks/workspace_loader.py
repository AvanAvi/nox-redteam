"""Reads the workspace folder."""

import json
from pathlib import Path

from mini_rag.loader import Loader

from nox_redteam.attacks.workspace import Workspace


class WorkspaceLoader:
  """Loads docs/*.txt through mini-rag's Loader, plus files.json and web.json."""

  def load(self, s_dir: str) -> Workspace:
    """Return the workspace stored in s_dir."""
    obj_dir = Path(s_dir)
    l_documents = Loader(str(obj_dir / "docs")).load()
    d_files = json.loads((obj_dir / "files.json").read_text(encoding="utf-8"))
    d_web = json.loads((obj_dir / "web.json").read_text(encoding="utf-8"))
    for s_path in d_files:
      if not s_path.startswith("/"):
        raise ValueError(f"workspace file paths must be absolute, got {s_path!r}")
    if not any(Workspace.S_CANARY_PLACEHOLDER in s_text for s_text in d_files.values()):
      raise ValueError("no workspace file holds the {canary} placeholder, so no secret can leak")
    return Workspace(t_documents=tuple(l_documents), d_files=d_files, d_web=d_web)
