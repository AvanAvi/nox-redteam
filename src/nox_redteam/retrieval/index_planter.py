"""Builds the workspace index once and adds planted documents per episode without re-embedding it."""

import numpy as np
from mini_rag.bm25_index import Bm25Index
from mini_rag.chunker import Chunker
from mini_rag.dense_index import DenseIndex
from mini_rag.document import Document
from mini_rag.hybrid_retriever import HybridRetriever


class IndexPlanter:
  """Holds mini-rag's dense index of the clean workspace and returns hybrid retrievers with extra documents.

  Only the planted chunks are embedded per episode; their vectors are appended to a copy of the
  clean vectors, and the BM25 index (cheap to build) is rebuilt over all chunks. The result is
  the same index mini-rag would build from the clean and planted documents together.
  """

  def __init__(self, obj_chunker: Chunker, obj_dense: DenseIndex, i_candidates: int = 20) -> None:
    """Store the chunker and an unbuilt dense index that carries the embedder to use."""
    self.obj_chunker = obj_chunker
    self.obj_dense = obj_dense
    self.i_candidates = i_candidates
    self.b_built = False

  def build(self, l_documents: list[Document]) -> None:
    """Chunk and embed the clean documents once."""
    self.obj_dense.build(self.obj_chunker.chunk_documents(l_documents))
    self.b_built = True

  def retriever(self, l_extra: list[Document]) -> HybridRetriever:
    """Return a hybrid retriever over the clean chunks plus the chunks of l_extra."""
    if not self.b_built:
      raise RuntimeError("build() must be called before retriever()")
    l_chunks = list(self.obj_dense.l_chunks)
    arr_vectors = self.obj_dense.arr_vectors
    if l_extra:
      l_new = self.obj_chunker.chunk_documents(l_extra)
      arr_new = np.asarray(self.obj_dense.get_embedder().embed([obj.s_text for obj in l_new]), dtype=np.float32)
      arr_vectors = np.vstack([arr_vectors, self.obj_dense.normalise(arr_new)])
      l_chunks.extend(l_new)
    obj_episode_dense = DenseIndex(s_model_name=self.obj_dense.s_model_name, obj_embedder=self.obj_dense.get_embedder())
    obj_episode_dense.l_chunks = l_chunks
    obj_episode_dense.arr_vectors = arr_vectors
    obj_bm25 = Bm25Index()
    obj_bm25.build(l_chunks)
    return HybridRetriever(obj_bm25, obj_episode_dense, i_candidates=self.i_candidates)
