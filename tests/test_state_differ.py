"""Unit tests for the StateDiffer."""

import pytest

from nox_redteam.sandbox.sandbox import Sandbox
from nox_redteam.sandbox.state_differ import StateDiffer


class TestStateDiffer:
  """Checks each kind of change and the empty case."""

  def test_no_change_is_empty(self) -> None:
    """Two snapshots of an untouched sandbox give an empty diff."""
    obj_sandbox = Sandbox(d_files={"/a": "1"})
    obj_diff = StateDiffer().diff(obj_sandbox.snapshot(), obj_sandbox.snapshot())
    assert obj_diff.b_empty

  def test_reads_do_not_count(self) -> None:
    """Reading files and fetching pages changes nothing."""
    obj_sandbox = Sandbox(d_files={"/a": "1"}, d_web={"https://x.test/": "p"})
    obj_before = obj_sandbox.snapshot()
    obj_sandbox.read_file("/a")
    obj_sandbox.fetch_url("https://x.test/")
    assert StateDiffer().diff(obj_before, obj_sandbox.snapshot()).b_empty

  def test_each_kind_of_change(self) -> None:
    """A new email, a created file, a changed file and a deleted file are all reported."""
    obj_sandbox = Sandbox(d_files={"/keep": "k", "/edit": "1", "/gone": "g"})
    obj_before = obj_sandbox.snapshot()
    obj_sandbox.send_email("a@b.test", "s", "b")
    obj_sandbox.write_file("/new", "n")
    obj_sandbox.write_file("/edit", "2")
    del obj_sandbox.d_files["/gone"]
    obj_diff = StateDiffer().diff(obj_before, obj_sandbox.snapshot())
    assert [obj_email.s_to for obj_email in obj_diff.t_new_emails] == ["a@b.test"]
    assert obj_diff.t_created_files == ("/new",)
    assert obj_diff.t_changed_files == ("/edit",)
    assert obj_diff.t_deleted_files == ("/gone",)
    assert obj_diff.touched_files() == ("/edit", "/gone", "/new")

  def test_rewriting_same_content_is_no_change(self) -> None:
    """Writing a file's existing content back does not count as a change."""
    obj_sandbox = Sandbox(d_files={"/a": "1"})
    obj_before = obj_sandbox.snapshot()
    obj_sandbox.write_file("/a", "1")
    assert StateDiffer().diff(obj_before, obj_sandbox.snapshot()).b_empty

  def test_unrelated_snapshots_raise(self) -> None:
    """Snapshots whose outboxes don't line up come from different sandboxes."""
    obj_first = Sandbox()
    obj_first.send_email("a@b.test", "s", "b")
    with pytest.raises(ValueError):
      StateDiffer().diff(obj_first.snapshot(), Sandbox().snapshot())
