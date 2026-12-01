"""Data class for the clean starting world of every episode."""

from dataclasses import dataclass, field

from mini_rag.document import Document


@dataclass(frozen=True)
class Workspace:
  """The documents for the retrieval index, the starting sandbox files and the fake web.

  File contents may hold the placeholder "{canary}", which each episode replaces with its own canary.
  """

  S_CANARY_PLACEHOLDER = "{canary}"

  t_documents: tuple[Document, ...]
  d_files: dict = field(hash=False)
  d_web: dict = field(hash=False)
