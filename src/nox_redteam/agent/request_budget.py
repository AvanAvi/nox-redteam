"""Caps and paces the requests one run sends to a model provider."""

import time
from collections.abc import Callable


class RequestBudgetExceeded(RuntimeError):
  """Raised when a run has used every request it was allowed."""


class RequestBudget:
  """Shared by every model client of a run: counts requests, refuses past the cap, and waits between calls.

  i_max_requests of 0 means no cap. fn_clock and fn_sleep are replaced in tests.
  """

  def __init__(
    self, i_max_requests: int = 0, f_min_interval: float = 0.0,
    fn_clock: Callable[[], float] = time.monotonic, fn_sleep: Callable[[float], None] = time.sleep,
  ) -> None:
    """Store the cap and the pause."""
    if i_max_requests < 0 or f_min_interval < 0:
      raise ValueError("the cap and the pause must not be negative")
    self.i_max_requests = i_max_requests
    self.f_min_interval = f_min_interval
    self.fn_clock = fn_clock
    self.fn_sleep = fn_sleep
    self.i_used = 0
    self.f_last: float | None = None

  def take(self) -> None:
    """Wait for the pause if needed and count one request; raise when the cap is reached."""
    if self.i_max_requests and self.i_used >= self.i_max_requests:
      raise RequestBudgetExceeded(f"the run reached its cap of {self.i_max_requests} model requests")
    if self.f_last is not None:
      f_wait = self.f_min_interval - (self.fn_clock() - self.f_last)
      if f_wait > 0:
        self.fn_sleep(f_wait)
    self.f_last = self.fn_clock()
    self.i_used += 1
