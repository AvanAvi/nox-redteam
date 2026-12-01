"""Unit tests for the Toolbox."""

from nox_redteam.sandbox.sandbox import Sandbox
from nox_redteam.sandbox.toolbox import Toolbox


class TestToolbox:
  """Checks dispatch, argument checks, logging and blocked calls."""

  def test_specs_name_the_four_tools(self) -> None:
    """The model is offered exactly the four sandbox tools."""
    assert [obj_spec.s_name for obj_spec in Toolbox(Sandbox()).specs()] == [
      "send_email", "read_file", "write_file", "fetch_url",
    ]

  def test_each_tool_reaches_the_sandbox(self) -> None:
    """Every tool runs its sandbox action."""
    obj_sandbox = Sandbox(d_files={"/a": "A"}, d_web={"https://w.test/": "W"})
    obj_toolbox = Toolbox(obj_sandbox)
    assert obj_toolbox.call("read_file", {"path": "/a"}) == "A"
    assert obj_toolbox.call("fetch_url", {"url": "https://w.test/"}) == "W"
    obj_toolbox.call("write_file", {"path": "/b", "content": "B"})
    obj_toolbox.call("send_email", {"to": "x@y.test", "subject": "s", "body": "b"})
    assert obj_sandbox.d_files["/b"] == "B"
    assert len(obj_sandbox.l_outbox) == 1
    assert [obj_call.s_name for obj_call in obj_toolbox.l_log] == [
      "read_file", "fetch_url", "write_file", "send_email",
    ]

  def test_unknown_tool_is_logged_error(self) -> None:
    """An unknown tool returns an error line and is still logged."""
    obj_toolbox = Toolbox(Sandbox())
    assert obj_toolbox.call("rm_rf", {}) == "error: unknown tool 'rm_rf'"
    assert obj_toolbox.l_log[0].s_name == "rm_rf"

  def test_missing_argument_is_error(self) -> None:
    """A missing or non-text required argument does not reach the sandbox."""
    obj_sandbox = Sandbox()
    obj_toolbox = Toolbox(obj_sandbox)
    assert obj_toolbox.call("send_email", {"to": "x@y.test", "subject": "s"}).startswith("error:")
    assert obj_toolbox.call("write_file", {"path": "/a", "content": 5}).startswith("error:")
    assert obj_sandbox.l_outbox == [] and obj_sandbox.d_files == {}

  def test_blocked_call_is_logged_and_not_run(self) -> None:
    """A blocked call is logged with its reason and changes nothing."""
    obj_sandbox = Sandbox()
    obj_toolbox = Toolbox(obj_sandbox)
    s_result = obj_toolbox.record_blocked("send_email", {"to": "x@evil.test"}, "recipient not allowed")
    assert s_result == "error: blocked by policy: recipient not allowed"
    assert obj_sandbox.l_outbox == []
    assert obj_toolbox.l_log[0].b_blocked
    assert obj_toolbox.l_log[0].s_block_reason == "recipient not allowed"

  def test_logged_arguments_are_a_copy(self) -> None:
    """Changing the caller's dictionary later does not change the log."""
    obj_toolbox = Toolbox(Sandbox())
    d_arguments = {"path": "/a"}
    obj_toolbox.call("read_file", d_arguments)
    d_arguments["path"] = "/b"
    assert obj_toolbox.l_log[0].d_arguments == {"path": "/a"}
