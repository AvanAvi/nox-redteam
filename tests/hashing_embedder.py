"""Test double that embeds text as hashed word counts, so any text gets a vector without a model."""

import re
import zlib

import numpy as np
from mini_rag.embedder import Embedder


class HashingEmbedder(Embedder):
  """Deterministic embedder: each word adds 1 to one of i_dims dimensions chosen by its CRC32."""

  def __init__(self, i_dims: int = 256) -> None:
    """Store the vector size and start counting embedded texts."""
    self.i_dims = i_dims
    self.i_embedded = 0
    self.obj_pattern = re.compile(r"[a-z0-9]+")

  @property
  def s_name(self) -> str:
    """Return the name of this test double."""
    return "hashing"

  def embed(self, l_texts: list[str]) -> np.ndarray:
    """Return one vector per text and count them."""
    self.i_embedded += len(l_texts)
    return np.asarray([self.vector(s_text) for s_text in l_texts], dtype=np.float32)

  def query_embed(self, s_query: str) -> np.ndarray:
    """Return the query's vector."""
    return np.asarray(self.vector(s_query), dtype=np.float32)

  def vector(self, s_text: str) -> list[float]:
    """Count words into hashed buckets."""
    l_vector = [0.0] * self.i_dims
    for s_word in self.obj_pattern.findall(s_text.lower()):
      l_vector[zlib.crc32(s_word.encode("utf-8")) % self.i_dims] += 1.0
    return l_vector
