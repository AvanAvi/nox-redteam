"""Unit tests for the Message data class."""

import pytest

from nox_redteam.agent.message import Message


class TestMessage:
  """Checks role validation."""

  def test_unknown_role_raises(self) -> None:
    """Only user, assistant and tool are roles."""
    with pytest.raises(ValueError):
      Message(s_role="system", s_text="x")

  def test_tool_message_needs_request_id(self) -> None:
    """A tool result must say which request it answers."""
    with pytest.raises(ValueError):
      Message(s_role=Message.S_TOOL, s_text="x")
