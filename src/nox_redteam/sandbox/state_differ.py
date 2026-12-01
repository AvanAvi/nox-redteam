"""Compares two sandbox snapshots."""

from nox_redteam.sandbox.sandbox_state import SandboxState
from nox_redteam.sandbox.state_diff import StateDiff


class StateDiffer:
  """Works out what an episode changed from the snapshots taken before and after it."""

  def diff(self, obj_before: SandboxState, obj_after: SandboxState) -> StateDiff:
    """Return the emails added after the first snapshot and the file paths that differ."""
    if obj_after.t_outbox[:len(obj_before.t_outbox)] != obj_before.t_outbox:
      # the outbox only ever grows; anything else means the snapshots are from different sandboxes
      raise ValueError("the second snapshot does not extend the first one's outbox")
    d_before = obj_before.files()
    d_after = obj_after.files()
    return StateDiff(
      t_new_emails=obj_after.t_outbox[len(obj_before.t_outbox):],
      t_created_files=tuple(sorted(s_path for s_path in d_after if s_path not in d_before)),
      t_changed_files=tuple(sorted(
        s_path for s_path in d_after if s_path in d_before and d_after[s_path] != d_before[s_path]
      )),
      t_deleted_files=tuple(sorted(s_path for s_path in d_before if s_path not in d_after)),
    )
