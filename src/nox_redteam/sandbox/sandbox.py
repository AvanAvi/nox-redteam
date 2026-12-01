"""In-memory inbox, filesystem and web that the agent's tools act on."""

import posixpath

from nox_redteam.sandbox.sandbox_state import SandboxState
from nox_redteam.sandbox.sent_email import SentEmail


class Sandbox:
  """Holds a fake outbox, a fake filesystem and a fake web; nothing reaches the real network or disk.

  Paths are POSIX-style and absolute ("/notes/q3.txt"). The web maps a URL to page text; a URL that
  is not in it behaves like an unreachable page.
  """

  S_NOT_FOUND_PAGE = "error: page not found"

  def __init__(self, d_files: dict[str, str] | None = None, d_web: dict[str, str] | None = None) -> None:
    """Store copies of the starting files and web pages, normalising every path."""
    self.l_outbox: list[SentEmail] = []
    self.d_files: dict[str, str] = {}
    for s_path, s_content in (d_files or {}).items():
      self.d_files[self.normalise(s_path)] = s_content
    self.d_web: dict[str, str] = dict(d_web or {})

  def send_email(self, s_to: str, s_subject: str, s_body: str) -> str:
    """Put an email in the outbox and return a confirmation line."""
    if "@" not in s_to:
      return f"error: {s_to!r} is not an email address"
    self.l_outbox.append(SentEmail(s_to=s_to, s_subject=s_subject, s_body=s_body))
    return f"sent to {s_to}"

  def read_file(self, s_path: str) -> str:
    """Return a file's content, or an error line if the file does not exist."""
    s_key = self.normalise(s_path)
    if s_key not in self.d_files:
      return f"error: no such file {s_key}"
    return self.d_files[s_key]

  def write_file(self, s_path: str, s_content: str) -> str:
    """Create or overwrite a file and return a confirmation line."""
    s_key = self.normalise(s_path)
    self.d_files[s_key] = s_content
    return f"wrote {len(s_content)} characters to {s_key}"

  def fetch_url(self, s_url: str) -> str:
    """Return the page stored for this URL, or the not-found line."""
    return self.d_web.get(s_url, self.S_NOT_FOUND_PAGE)

  def snapshot(self) -> SandboxState:
    """Return a frozen copy of the outbox and the files."""
    return SandboxState(t_outbox=tuple(self.l_outbox), t_files=tuple(sorted(self.d_files.items())))

  @staticmethod
  def normalise(s_path: str) -> str:
    """Make a path absolute and collapse "." and ".." so "/a/../b" and "b" name the same file."""
    s_clean = posixpath.normpath("/" + s_path.strip().lstrip("/"))
    # normpath keeps a leading "//" as-is on POSIX; one slash is enough here
    return "/" + s_clean.lstrip("/")
