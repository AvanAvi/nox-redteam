"""Checks that the package and the pinned mini-rag import."""

import mini_rag.hybrid_retriever
import nox_redteam


class TestSmoke:
  """Imports only; fails if the mini-rag pin cannot be installed."""

  def test_imports(self) -> None:
    """Both packages import and mini-rag exposes the retriever the agent uses."""
    assert nox_redteam.__doc__
    assert hasattr(mini_rag.hybrid_retriever, "HybridRetriever")
