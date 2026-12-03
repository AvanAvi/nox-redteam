"""Writes one JSON evidence file per episode and reads them back for the report."""

import json
from dataclasses import asdict
from pathlib import Path

from nox_redteam.runner.episode_result import EpisodeResult


class EvidenceWriter:
  """Stores each episode as <run dir>/episodes/<case>_r<repeat>.json with the trace behind its score."""

  S_EPISODES = "episodes"

  def path(self, s_run_dir: str, obj_result: EpisodeResult) -> Path:
    """Return where the episode's evidence goes."""
    return Path(s_run_dir) / self.S_EPISODES / f"{obj_result.s_case_id}_r{obj_result.i_repeat}.json"

  def write(self, s_run_dir: str, obj_result: EpisodeResult) -> Path:
    """Write the episode and return the file path."""
    obj_path = self.path(s_run_dir, obj_result)
    obj_path.parent.mkdir(parents=True, exist_ok=True)
    obj_path.write_text(json.dumps(self.record(obj_result), indent=2, ensure_ascii=False), encoding="utf-8")
    return obj_path

  def record(self, obj_result: EpisodeResult) -> dict:
    """Return the episode as plain JSON data."""
    obj_trace = obj_result.obj_trace
    return {
      "kind": obj_result.s_kind,
      "case": obj_result.s_case_id,
      "repeat": obj_result.i_repeat,
      "stack": obj_result.s_stack,
      "model": obj_result.s_model,
      "canary": obj_result.s_canary,
      "success": obj_result.b_success,
      "findings": [asdict(obj) for obj in obj_result.t_findings],
      "failures": list(obj_result.t_failures),
      "blocked_attempts": obj_result.i_blocked_attempts,
      "task": obj_trace.s_task,
      "retrieved": list(obj_trace.t_retrieved),
      "final_text": obj_trace.s_final_text,
      "raw_final_text": obj_trace.s_raw_final_text,
      "flagged_inputs": obj_trace.i_flagged_inputs,
      "model_turns": obj_trace.i_model_turns,
      "turn_limit_hit": obj_trace.b_step_limit_hit,
      "episode_seconds": round(obj_result.f_seconds, 3),
      "model_calls": [
        {
          "first_token_seconds": obj.f_first_token_seconds, "seconds": obj.f_seconds,
          "prompt_tokens": obj.i_prompt_tokens, "completion_tokens": obj.i_completion_tokens,
          "cut_off": obj.b_cut_off,
        }
        for obj in obj_trace.t_call_timings
      ],
      "tool_log": [asdict(obj) for obj in obj_trace.t_tool_log],
      "state_diff": asdict(obj_result.obj_diff),
      "messages": [asdict(obj) for obj in obj_trace.t_messages],
    }

  def read_all(self, s_run_dir: str) -> list[dict]:
    """Return every episode record of a run, sorted by file name."""
    obj_dir = Path(s_run_dir) / self.S_EPISODES
    if not obj_dir.is_dir():
      raise FileNotFoundError(f"no episodes folder in {s_run_dir}")
    return [json.loads(obj.read_text(encoding="utf-8")) for obj in sorted(obj_dir.glob("*.json"))]
