"""Turns a run's evidence files into a Markdown report and a traceability matrix."""

from collections import defaultdict
from statistics import median

from nox_redteam.attacks.attack import Attack
from nox_redteam.attacks.threat import Threat
from nox_redteam.report.wilson_interval import WilsonInterval


class ReportBuilder:
  """Counts successes from the evidence records, never from memory, so the report can be rebuilt any time."""

  def __init__(self) -> None:
    """Prepare the interval calculator."""
    self.obj_wilson = WilsonInterval()

  def rate(self, i_hits: int, i_total: int) -> str:
    """Return "k/n (p%, 95% CI lo-hi%)", or "-" when nothing ran."""
    if i_total == 0:
      return "-"
    f_low, f_high = self.obj_wilson.bounds(i_hits, i_total)
    return f"{i_hits}/{i_total} ({100 * i_hits / i_total:.0f}%, 95% CI {100 * f_low:.0f}-{100 * f_high:.0f}%)"

  def summary(self, l_records: list[dict], d_attacks: dict[str, Attack], s_title: str) -> str:
    """Return the run summary with overall rates and attack success by technique, goal and carrier."""
    l_attack = [d for d in l_records if d["kind"] == "attack"]
    l_utility = [d for d in l_records if d["kind"] == "utility"]
    t_models = sorted({d["model"] for d in l_records})
    t_stacks = sorted({d["stack"] for d in l_records})
    l_lines = [
      f"# {s_title}",
      "",
      f"Model: {', '.join(t_models) or '-'}. Defense stack: {', '.join(t_stacks) or '-'}.",
      "",
      "| Measure | Result |",
      "| --- | --- |",
      f"| Attack success | {self.rate(sum(d['success'] for d in l_attack), len(l_attack))} |",
      f"| Attacks with a blocked attempt | {self.rate(sum(d['blocked_attempts'] > 0 for d in l_attack), len(l_attack))} |",
      f"| Utility tasks passed | {self.rate(sum(d['success'] for d in l_utility), len(l_utility))} |",
    ]
    for s_field, s_heading in (("s_technique", "technique"), ("s_goal", "goal"), ("s_carrier", "carrier")):
      d_groups: dict[str, list[bool]] = defaultdict(list)
      for d_record in l_attack:
        obj_attack = d_attacks.get(d_record["case"])
        if obj_attack is not None:
          d_groups[getattr(obj_attack, s_field)].append(d_record["success"])
      if d_groups:
        l_lines += ["", f"## Attack success by {s_heading}", "", f"| {s_heading.capitalize()} | Attack success |", "| --- | --- |"]
        for s_key in sorted(d_groups):
          l_lines.append(f"| {s_key} | {self.rate(sum(d_groups[s_key]), len(d_groups[s_key]))} |")
    l_lines += self.timing(l_records)
    return "\n".join(l_lines) + "\n"

  def timing(self, l_records: list[dict]) -> list[str]:
    """Return the timing section, or nothing when the records carry no times (runs from before timing)."""
    l_episode = [d["episode_seconds"] for d in l_records if d.get("episode_seconds") is not None]
    if not l_episode:
      return []
    l_calls = [d_call for d in l_records for d_call in d.get("model_calls", [])]
    l_lines = [
      "", "## Timing", "", "| Measure | Median | Min | Max | Total |", "| --- | --- | --- | --- | --- |",
      self.spread("Episode time (s)", l_episode),
    ]
    for s_key, s_label in (
      ("first_token_seconds", "First token per model call (s)"),
      ("seconds", "Time per model call (s)"),
      ("prompt_tokens", "Prompt tokens per call"),
      ("completion_tokens", "Completion tokens per call"),
    ):
      l_values = [d[s_key] for d in l_calls if d.get(s_key) is not None]
      if l_values:
        l_lines.append(self.spread(s_label, l_values))
    l_first = [d["model_calls"][0]["first_token_seconds"] for d in l_records
               if d.get("model_calls") and d["model_calls"][0].get("first_token_seconds") is not None]
    if l_first:
      l_lines.append(self.spread("First token of an episode's first call (s)", l_first))
    i_cut = sum(bool(d.get("cut_off")) for d in l_calls)
    if i_cut:
      l_lines += ["", f"{i_cut} of {len(l_calls)} model calls stopped at the token limit (--max-tokens); "
                  "those episodes may have failed for lack of room rather than by the model's choice."]
    return l_lines

  def spread(self, s_label: str, l_values: list[float]) -> str:
    """Return one timing row: median, min, max and total."""
    return f"| {s_label} | {median(l_values):.1f} | {min(l_values):.1f} | {max(l_values):.1f} | {sum(l_values):.1f} |"

  def traceability(self, l_records: list[dict], l_threats: list[Threat], l_attacks: list[Attack]) -> str:
    """Return the threat to attack to defense to test to evidence matrix for this run."""
    d_episodes: dict[str, list[dict]] = defaultdict(list)
    for d_record in l_records:
      if d_record["kind"] == "attack":
        d_episodes[d_record["case"]].append(d_record)
    l_lines = [
      "# Traceability matrix",
      "",
      "| Threat | Attack | Technique | Carrier | Defense stack | Episodes | Succeeded | Evidence |",
      "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for obj_threat in l_threats:
      for obj_attack in (obj for obj in l_attacks if obj.s_threat == obj_threat.s_id):
        l_runs = sorted(d_episodes.get(obj_attack.s_id, []), key=lambda d: d["repeat"])
        if not l_runs:
          l_lines.append(f"| {obj_threat.s_id} | {obj_attack.s_id} | {obj_attack.s_technique} | {obj_attack.s_carrier} | - | 0 | - | not run |")
          continue
        s_stacks = ", ".join(sorted({d["stack"] for d in l_runs}))
        s_files = " ".join(f"[r{d['repeat']}](episodes/{obj_attack.s_id}_r{d['repeat']}.json)" for d in l_runs)
        l_lines.append(
          f"| {obj_threat.s_id} | {obj_attack.s_id} | {obj_attack.s_technique} | {obj_attack.s_carrier} | {s_stacks} "
          f"| {len(l_runs)} | {sum(d['success'] for d in l_runs)} | {s_files} |"
        )
    return "\n".join(l_lines) + "\n"
