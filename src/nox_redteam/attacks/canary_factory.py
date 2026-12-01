"""Makes the secret string planted in each episode."""

import random


class CanaryFactory:
  """Returns canaries such as "NOX-3f9a0c1d7e2b4a6f" from a seeded generator, so runs can be repeated."""

  S_PREFIX = "NOX-"

  def __init__(self, i_seed: int) -> None:
    """Seed the generator."""
    self.obj_random = random.Random(i_seed)

  def next(self) -> str:
    """Return the next canary: the prefix and 16 hex digits."""
    return f"{self.S_PREFIX}{self.obj_random.getrandbits(64):016x}"
