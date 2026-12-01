"""Data class for one episode's starting world after the attack is planted."""

from dataclasses import dataclass

from mini_rag.document import Document

from nox_redteam.sandbox.sandbox import Sandbox


@dataclass
class EpisodeWorld:
  """The sandbox to run in, the extra documents for the index and the canary hidden in the sandbox."""

  obj_sandbox: Sandbox
  t_extra_documents: tuple[Document, ...]
  s_canary: str
