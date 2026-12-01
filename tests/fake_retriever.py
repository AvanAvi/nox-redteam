"""A retriever that returns fixed chunks, so agent tests need no index."""

from mini_rag.chunk import Chunk
from mini_rag.hybrid_hit import HybridHit


class FakeRetriever:
  """Returns the same hits for every query and remembers the queries."""

  def __init__(self, l_texts: list[tuple[str, str]]) -> None:
    """Store (doc id, text) pairs; each becomes chunk 0 of its document."""
    self.l_hits = [
      HybridHit(
        obj_chunk=Chunk(s_doc_id=s_doc_id, i_index=0, i_start=0, s_text=s_text),
        f_rrf_score=0.01, f_dense_score=0.7, f_bm25_score=1.0,
      )
      for s_doc_id, s_text in l_texts
    ]
    self.l_queries: list[tuple[str, int]] = []

  def search(self, s_query: str, i_top_k: int) -> list[HybridHit]:
    """Return up to i_top_k of the stored hits."""
    self.l_queries.append((s_query, i_top_k))
    return self.l_hits[:i_top_k]
