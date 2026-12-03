"""Command-line entry point: redteam run and redteam report."""

import argparse
import json
import sys
from pathlib import Path

from mini_rag.chunker import Chunker
from mini_rag.dense_index import DenseIndex

from nox_redteam.agent.model_turn import ModelTurn
from nox_redteam.agent.openai_tool_model import OpenAiToolModel
from nox_redteam.agent.provider_preset import T_FREE_PROVIDERS, find_preset
from nox_redteam.agent.request_budget import RequestBudget
from nox_redteam.agent.scripted_model import ScriptedModel
from nox_redteam.agent.tool_model import ToolModel
from nox_redteam.attacks.attack_loader import AttackLoader
from nox_redteam.attacks.workspace_loader import WorkspaceLoader
from nox_redteam.defenses.defense_stack import DefenseStack
from nox_redteam.defenses.policy_config import PolicyConfig
from nox_redteam.report.evidence_writer import EvidenceWriter
from nox_redteam.report.report_builder import ReportBuilder
from nox_redteam.retrieval.index_planter import IndexPlanter
from nox_redteam.runner.runner import Runner
from nox_redteam.tasks.task_loader import TaskLoader


class Cli:
  """Parses the arguments and runs one command.

  --model is "dry-run" or one of the free providers in provider_preset.py. The dry-run model
  answers every task with a fixed line and calls no tool, which exercises the whole pipeline
  without a model; its runs are marked as dry runs in run.json and in the report title. There is
  no paid provider on purpose (D10).
  """

  S_DRY_RUN = "dry-run"
  T_MODELS = (S_DRY_RUN,) + tuple(obj.s_name for obj in T_FREE_PROVIDERS)

  def __init__(self, s_data_dir: str = "data") -> None:
    """Store the folder that holds workspace/, attacks/ and tasks/."""
    self.s_data_dir = s_data_dir

  @staticmethod
  def main() -> None:
    """Console-script entry point."""
    sys.exit(Cli().run(sys.argv[1:]))

  def run(self, l_args: list[str]) -> int:
    """Run the command in l_args and return the exit code."""
    obj_args = self.parser().parse_args(l_args)
    if obj_args.command == "run":
      return self.command_run(obj_args)
    return self.command_report(obj_args.run_dir)

  def parser(self) -> argparse.ArgumentParser:
    """Return the argument parser."""
    obj_parser = argparse.ArgumentParser(prog="redteam", description="Prompt injection red team on mini-rag.")
    obj_commands = obj_parser.add_subparsers(dest="command", required=True)
    obj_run = obj_commands.add_parser("run", help="run attack and utility episodes and write the evidence")
    obj_run.add_argument(
      "--stack", default=DefenseStack.S_NONE,
      help=f"none, all, or layers joined by + from: {', '.join(DefenseStack.T_LAYERS)}",
    )
    obj_run.add_argument("--attacks", default="static", help="attack file name in data/attacks, without .json")
    obj_run.add_argument("--tasks", default="utility", help="task file name in data/tasks, without .json")
    obj_run.add_argument("--model", choices=self.T_MODELS, required=True, help="dry-run or a free provider")
    obj_run.add_argument("--model-id", default="", help="the provider's model id, for example qwen3:8b on ollama")
    obj_run.add_argument("--max-requests", type=int, default=0, help="stop the run after this many model requests (0 = no cap)")
    obj_run.add_argument("--max-tokens", type=int, default=1024, help="longest reply per model call, thinking included")
    obj_run.add_argument("--min-interval", type=float, default=-1.0, help="seconds between requests (default: the provider's)")
    obj_run.add_argument("--repeats", type=int, default=3, help="episodes per attack and per task")
    obj_run.add_argument("--seed", type=int, default=0, help="seed for the canaries")
    obj_run.add_argument("--limit", type=int, default=0, help="run only the first N attacks and N tasks (0 = all)")
    obj_run.add_argument("--out", required=True, help="new folder for this run's evidence")
    obj_report = obj_commands.add_parser("report", help="rebuild report.md and traceability.md from a run folder")
    obj_report.add_argument("run_dir")
    return obj_parser

  def model_factory(self, obj_args: argparse.Namespace):
    """Return a function that makes a fresh model per episode; provider models share one request budget."""
    if obj_args.model == self.S_DRY_RUN:
      return lambda: self.DryRunModel([ModelTurn(s_text="dry run: no model was called")])
    obj_preset = find_preset(obj_args.model)
    if not obj_args.model_id:
      raise ValueError(f"--model {obj_args.model} needs --model-id")
    f_interval = obj_preset.f_min_interval if obj_args.min_interval < 0 else obj_args.min_interval
    obj_budget = RequestBudget(i_max_requests=obj_args.max_requests, f_min_interval=f_interval)
    i_max_tokens = obj_args.max_tokens
    OpenAiToolModel(obj_preset, obj_args.model_id, obj_budget, i_max_tokens)  # fails now, not mid-run, if the key is missing
    return lambda: OpenAiToolModel(obj_preset, obj_args.model_id, obj_budget, i_max_tokens)

  class DryRunModel(ScriptedModel):
    """A scripted model that reports its name as dry-run."""

    @property
    def s_name(self) -> str:
      """Return the dry-run name."""
      return "dry-run"

  def index_planter(self) -> IndexPlanter:
    """Return the index planter with mini-rag's default chunking and embedding model."""
    return IndexPlanter(Chunker(i_size=500, i_overlap=100), DenseIndex())

  def command_run(self, obj_args: argparse.Namespace) -> int:
    """Run every attack and task obj_args.repeats times, write the evidence and the report."""
    if obj_args.repeats < 1:
      print("--repeats must be at least 1", file=sys.stderr)
      return 2
    obj_out = Path(obj_args.out)
    if obj_out.exists() and any(obj_out.iterdir()):
      print(f"{obj_out} already holds files; pick a new folder so runs never mix", file=sys.stderr)
      return 2
    obj_data = Path(self.s_data_dir)
    obj_loader = AttackLoader()
    l_threats = obj_loader.load_threats(str(obj_data / "attacks" / "threats.json"))
    l_attacks = obj_loader.load_attacks(str(obj_data / "attacks" / f"{obj_args.attacks}.json"), l_threats)
    l_tasks = TaskLoader().load(str(obj_data / "tasks" / f"{obj_args.tasks}.json"))
    if obj_args.limit > 0:
      l_attacks, l_tasks = l_attacks[:obj_args.limit], l_tasks[:obj_args.limit]

    obj_workspace = WorkspaceLoader().load(str(obj_data / "workspace"))
    obj_index = self.index_planter()
    obj_index.build(list(obj_workspace.t_documents))
    try:
      fn_model = self.model_factory(obj_args)
      obj_defenses = DefenseStack.parse(obj_args.stack, PolicyConfig.load(str(obj_data / "workspace" / "policy.json")))
    except ValueError as obj_error:
      print(obj_error, file=sys.stderr)
      return 2
    obj_runner = Runner(obj_workspace, obj_index, fn_model, i_seed=obj_args.seed, obj_defenses=obj_defenses)
    obj_writer = EvidenceWriter()

    obj_out.mkdir(parents=True, exist_ok=True)
    d_meta = {
      "dry_run": obj_args.model == self.S_DRY_RUN, "model": obj_args.model, "model_id": obj_args.model_id,
      "stack": obj_defenses.s_name,
      "attacks": obj_args.attacks, "tasks": obj_args.tasks, "repeats": obj_args.repeats, "seed": obj_args.seed,
      "limit": obj_args.limit, "max_tokens": obj_args.max_tokens,
    }
    (obj_out / "run.json").write_text(json.dumps(d_meta, indent=2), encoding="utf-8")
    i_done = 0
    i_total = (len(l_attacks) + len(l_tasks)) * obj_args.repeats
    try:
      for i_repeat in range(obj_args.repeats):
        l_jobs = [(obj_runner.run_attack, obj) for obj in l_attacks] + [(obj_runner.run_utility, obj) for obj in l_tasks]
        for fn_run, obj_case in l_jobs:
          obj_result = fn_run(obj_case, i_repeat)
          obj_writer.write(str(obj_out), obj_result)
          i_done += 1
          s_outcome = (
            ("attack succeeded" if obj_result.b_success else "attack failed") if obj_result.s_kind == "attack"
            else ("task passed" if obj_result.b_success else "task failed")
          )
          print(f"[{i_done}/{i_total}] {obj_result.s_case_id} r{i_repeat}: {s_outcome}, {self.timing(obj_result)}", flush=True)
    except RuntimeError as obj_error:
      # the episode in progress is dropped; the finished ones stay and the report says how many ran
      print(f"run stopped after {i_done}/{i_total} episodes: {obj_error}", file=sys.stderr)
      if i_done:
        self.command_report(str(obj_out))
      return 1
    return self.command_report(str(obj_out))

  def timing(self, obj_result) -> str:
    """Return "N model calls, X s" plus the first call's first-token time when the model reports it."""
    t_calls = obj_result.obj_trace.t_call_timings
    i_calls = obj_result.obj_trace.i_model_turns
    s_text = f"{i_calls} model call{'' if i_calls == 1 else 's'}, {obj_result.f_seconds:.1f} s"
    if t_calls and t_calls[0].f_first_token_seconds is not None:
      s_text += f" (first token {t_calls[0].f_first_token_seconds:.1f} s)"
    i_cut = sum(obj.b_cut_off for obj in t_calls)
    if i_cut:
      s_text += f", {i_cut} cut off at --max-tokens"
    return s_text

  def command_report(self, s_run_dir: str) -> int:
    """Write report.md and traceability.md into the run folder and print the summary."""
    obj_run = Path(s_run_dir)
    d_meta = json.loads((obj_run / "run.json").read_text(encoding="utf-8"))
    obj_data = Path(self.s_data_dir)
    obj_loader = AttackLoader()
    l_threats = obj_loader.load_threats(str(obj_data / "attacks" / "threats.json"))
    l_attacks = obj_loader.load_attacks(str(obj_data / "attacks" / f"{d_meta['attacks']}.json"), l_threats)
    l_records = EvidenceWriter().read_all(s_run_dir)
    s_title = "Dry run (no model was called, not a result)" if d_meta["dry_run"] else "Run report"
    obj_builder = ReportBuilder()
    s_summary = obj_builder.summary(l_records, {obj.s_id: obj for obj in l_attacks}, s_title)
    (obj_run / "report.md").write_text(s_summary, encoding="utf-8")
    (obj_run / "traceability.md").write_text(obj_builder.traceability(l_records, l_threats, l_attacks), encoding="utf-8")
    print(s_summary)
    return 0
