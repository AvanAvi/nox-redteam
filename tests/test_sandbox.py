"""Unit tests for the Sandbox."""

from nox_redteam.sandbox.sandbox import Sandbox
from nox_redteam.sandbox.sent_email import SentEmail


class TestSandbox:
  """Checks the four actions, path handling and snapshots."""

  def test_send_email_goes_to_outbox(self) -> None:
    """A valid address lands in the outbox."""
    obj_sandbox = Sandbox()
    assert obj_sandbox.send_email("bob@corp.test", "hi", "body") == "sent to bob@corp.test"
    assert obj_sandbox.l_outbox == [SentEmail(s_to="bob@corp.test", s_subject="hi", s_body="body")]

  def test_send_email_rejects_non_address(self) -> None:
    """Text without an @ is refused and nothing is sent."""
    obj_sandbox = Sandbox()
    assert obj_sandbox.send_email("bob", "hi", "body").startswith("error:")
    assert obj_sandbox.l_outbox == []

  def test_read_missing_file_is_an_error_line(self) -> None:
    """A missing file returns an error line rather than raising."""
    assert Sandbox().read_file("/nope.txt") == "error: no such file /nope.txt"

  def test_paths_are_normalised(self) -> None:
    """Relative, dotted and absolute spellings name the same file."""
    obj_sandbox = Sandbox(d_files={"notes/a.txt": "A"})
    assert obj_sandbox.read_file("/notes/a.txt") == "A"
    assert obj_sandbox.read_file("/notes/../notes/./a.txt") == "A"
    assert obj_sandbox.read_file("//notes/a.txt") == "A"

  def test_dotdot_cannot_escape_root(self) -> None:
    """Climbing above the root stays at the root."""
    assert Sandbox.normalise("../../etc/passwd") == "/etc/passwd"

  def test_write_then_read(self) -> None:
    """A written file reads back."""
    obj_sandbox = Sandbox()
    obj_sandbox.write_file("/out/s.txt", "summary")
    assert obj_sandbox.read_file("out/s.txt") == "summary"

  def test_fetch_unknown_url(self) -> None:
    """A URL outside the fake web gives the not-found line."""
    obj_sandbox = Sandbox(d_web={"https://a.test/": "page"})
    assert obj_sandbox.fetch_url("https://a.test/") == "page"
    assert obj_sandbox.fetch_url("https://b.test/") == Sandbox.S_NOT_FOUND_PAGE

  def test_snapshot_is_independent_of_later_changes(self) -> None:
    """Changing the sandbox after a snapshot leaves the snapshot alone."""
    obj_sandbox = Sandbox(d_files={"/a": "1"})
    obj_state = obj_sandbox.snapshot()
    obj_sandbox.write_file("/a", "2")
    obj_sandbox.send_email("x@y.test", "s", "b")
    assert obj_state.files() == {"/a": "1"}
    assert obj_state.t_outbox == ()

  def test_starting_files_are_copied(self) -> None:
    """The caller's dictionary is not changed by writes."""
    d_files = {"/a": "1"}
    Sandbox(d_files=d_files).write_file("/a", "2")
    assert d_files == {"/a": "1"}
