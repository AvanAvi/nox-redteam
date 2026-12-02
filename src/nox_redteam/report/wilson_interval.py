"""Confidence interval for a success rate."""

import math


class WilsonInterval:
  """The Wilson score interval, which stays inside 0 to 1 and behaves at 0 and n successes."""

  F_Z_95 = 1.959963984540054

  def bounds(self, i_successes: int, i_total: int, f_z: float = F_Z_95) -> tuple[float, float]:
    """Return the (low, high) bounds of the rate i_successes / i_total."""
    if i_total < 1:
      raise ValueError("an interval needs at least one trial")
    if not 0 <= i_successes <= i_total:
      raise ValueError(f"successes must be between 0 and {i_total}, got {i_successes}")
    f_rate = i_successes / i_total
    f_denominator = 1 + f_z * f_z / i_total
    f_centre = (f_rate + f_z * f_z / (2 * i_total)) / f_denominator
    f_margin = f_z * math.sqrt(f_rate * (1 - f_rate) / i_total + f_z * f_z / (4 * i_total * i_total)) / f_denominator
    return max(0.0, f_centre - f_margin), min(1.0, f_centre + f_margin)
